"""Article authoring, autosave, scheduling, publishing, versions, and reading endpoints."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.sanitize import compute_reading_metrics, sanitize_html, slugify, strip_plain_text
from app.dependencies.auth import (
    AuthContext,
    get_current_user,
    get_optional_user,
    get_supabase_client,
)
from app.schemas.editorial import (
    ArticleCreateRequest,
    ArticleScheduleRequest,
    ArticleUpdateRequest,
    ArticleViewTrackRequest,
)
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/articles", tags=["articles"])


async def _ensure_article_owner(
    supabase: SupabaseClient, article_id: UUID, user: AuthContext
) -> Dict[str, Any]:
    article = await supabase.select(
        "articles",
        filters={"id": f"eq.{article_id}"},
        user_jwt=user.raw_token,
        single=True,
    )
    if not article:
        raise HTTPException(status_code=404, detail={"code": "article_not_found", "message": "Article not found."})
    if article["author_id"] != user.user_id and not user.has_any_role({"admin", "moderator"}):
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Not authorized for this article."})
    return article


async def _sync_article_tags(
    supabase: SupabaseClient, article_id: str, tag_names: List[str], user_jwt: str
) -> None:
    await supabase.delete("article_tags", filters={"article_id": f"eq.{article_id}"}, user_jwt=user_jwt)
    for raw_tag in tag_names[:8]:
        cleaned = strip_plain_text(raw_tag)[:40]
        if not cleaned:
            continue
        t_slug = slugify(cleaned, fallback="topic")[:40]
        existing = await supabase.select("tags", filters={"slug": f"eq.{t_slug}"}, user_jwt=user_jwt, single=True)
        if not existing:
            created = await supabase.insert(
                "tags",
                {"slug": t_slug, "name": cleaned},
                user_jwt=user_jwt,
                upsert=True,
                on_conflict="slug",
            )
            tag_row = created[0] if isinstance(created, list) and created else created
        else:
            tag_row = existing
        if tag_row and tag_row.get("id"):
            await supabase.insert(
                "article_tags",
                {"article_id": article_id, "tag_id": tag_row["id"]},
                user_jwt=user_jwt,
                upsert=True,
                on_conflict="article_id,tag_id",
            )


@router.get("")
async def list_public_articles(
    status_filter: Optional[str] = Query(default="published", alias="status"),
    category: Optional[str] = None,
    tag: Optional[str] = None,
    mine: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    offset = (page - 1) * page_size
    filters: Dict[str, str] = {}

    if mine:
        if not viewer:
            raise HTTPException(status_code=401, detail={"code": "authentication_required", "message": "Sign in required."})
        filters["author_id"] = f"eq.{viewer.user_id}"
        if status_filter and status_filter in {"draft", "scheduled", "published", "archived"}:
            filters["status"] = f"eq.{status_filter}"
        order = "updated_at.desc"
    else:
        # Never expose draft, scheduled, or archived articles publicly
        filters["status"] = "eq.published"
        order = "published_at.desc"

    if category:
        cat = await supabase.select("categories", columns="id", filters={"slug": f"eq.{category}"}, single=True)
        if cat:
            filters["category_id"] = f"eq.{cat['id']}"

    if tag:
        tag_row = await supabase.select("tags", columns="id", filters={"slug": f"eq.{tag}"}, single=True)
        if tag_row:
            tag_links = await supabase.select("article_tags", columns="article_id", filters={"tag_id": f"eq.{tag_row['id']}"})
            article_ids = [row["article_id"] for row in (tag_links or [])]
            if not article_ids:
                return {"items": [], "page": page, "page_size": page_size}
            filters["id"] = f"in.({','.join(article_ids)})"

    rows = await supabase.select(
        "articles",
        columns=(
            "id,slug,title,subtitle,excerpt,cover_image_url,status,is_premium,"
            "word_count,reading_time_minutes,views_count,likes_count,comments_count,"
            "bookmarks_count,scheduled_at,published_at,updated_at,"
            "author:profiles!articles_author_id_fkey(id,username,display_name,avatar_url),"
            "category:categories(id,slug,name,accent_color)"
        ),
        filters=filters,
        order=order,
        limit=page_size,
        offset=offset,
        user_jwt=viewer.raw_token if viewer else None,
    )
    return {"items": rows or [], "page": page, "page_size": page_size}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_article(
    body: ArticleCreateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    safe_html = sanitize_html(body.content_html)
    words, read_mins = compute_reading_metrics(body.content_markdown, safe_html)
    base_slug = body.slug or slugify(body.title)
    unique_slug = f"{base_slug}-{str(uuid4())[:6]}"
    excerpt = body.excerpt.strip() or strip_plain_text(body.subtitle or safe_html or body.content_markdown)[:240]

    payload: Dict[str, Any] = {
        "author_id": user.user_id,
        "title": strip_plain_text(body.title)[:220],
        "subtitle": strip_plain_text(body.subtitle)[:300],
        "excerpt": excerpt,
        "content_markdown": body.content_markdown,
        "content_html": safe_html,
        "cover_image_url": body.cover_image_url,
        "category_id": str(body.category_id) if body.category_id else None,
        "slug": unique_slug,
        "seo_title": body.seo_title,
        "seo_description": body.seo_description,
        "canonical_url": body.canonical_url,
        "is_premium": body.is_premium,
        "status": "draft",
        "word_count": words,
        "reading_time_minutes": read_mins,
        "last_autosaved_at": datetime.now(timezone.utc).isoformat(),
    }

    created = await supabase.insert("articles", payload, user_jwt=user.raw_token)
    article = created[0] if isinstance(created, list) else created

    if body.tags:
        await _sync_article_tags(supabase, article["id"], body.tags, user.raw_token)

    await supabase.insert(
        "article_versions",
        {
            "article_id": article["id"],
            "editor_id": user.user_id,
            "version_number": 1,
            "title": article["title"],
            "subtitle": article["subtitle"],
            "content_markdown": article["content_markdown"],
            "content_html": article["content_html"],
            "change_summary": "Initial draft",
        },
        user_jwt=user.raw_token,
    )
    return {"article": article}


@router.get("/reading-history")
async def get_reading_history(
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select(
        "reading_history",
        columns=(
            "id,progress_percent,last_read_at,"
            "article:articles(id,slug,title,subtitle,cover_image_url,reading_time_minutes,"
            "author:profiles!articles_author_id_fkey(id,username,display_name,avatar_url))"
        ),
        filters={"user_id": f"eq.{user.user_id}"},
        order="last_read_at.desc",
        limit=50,
        user_jwt=user.raw_token,
    )
    return {"items": rows or []}


@router.get("/{slug_or_id}")
async def get_article_detail(
    slug_or_id: str,
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    is_uuid = False
    try:
        UUID(slug_or_id)
        is_uuid = True
    except ValueError:
        is_uuid = False

    filter_key = "id" if is_uuid else "slug"
    article = await supabase.select(
        "articles",
        columns=(
            "*,author:profiles!articles_author_id_fkey(id,username,display_name,bio,avatar_url,followers_count),"
            "category:categories(id,slug,name,accent_color)"
        ),
        filters={filter_key: f"eq.{slug_or_id}"},
        user_jwt=viewer.raw_token if viewer else None,
        single=True,
    )
    if not article:
        raise HTTPException(status_code=404, detail={"code": "article_not_found", "message": "Article not found."})

    now_utc = datetime.now(timezone.utc)
    is_owner = viewer is not None and (
        viewer.user_id == article["author_id"] or viewer.has_any_role({"admin", "moderator"})
    )

    if article["status"] != "published" and not is_owner:
        raise HTTPException(status_code=404, detail={"code": "article_not_found", "message": "Article not found."})

    if article.get("published_at"):
        pub_dt = datetime.fromisoformat(article["published_at"].replace("Z", "+00:00"))
        if pub_dt > now_utc and not is_owner:
            raise HTTPException(status_code=404, detail={"code": "article_not_found", "message": "Article not found."})

    # Server-side premium entitlement check
    paywalled = False
    if article.get("is_premium") and not is_owner:
        entitled = False
        if viewer:
            ent = await supabase.select(
                "subscription_entitlements",
                filters={
                    "user_id": f"eq.{viewer.user_id}",
                    "entitlement_key": "eq.premium_articles",
                    "is_active": "eq.true",
                },
                user_jwt=viewer.raw_token,
                single=True,
            )
            entitled = ent is not None
        if not entitled:
            paywalled = True
            article["content_html"] = sanitize_html(f"<p>{article.get('excerpt', '')}</p>")
            article["content_markdown"] = article.get("excerpt", "")

    tag_links = await supabase.select(
        "article_tags",
        columns="tag:tags(id,slug,name)",
        filters={"article_id": f"eq.{article['id']}"},
        user_jwt=viewer.raw_token if viewer else None,
    )
    tags = [row["tag"] for row in (tag_links or []) if row.get("tag")]

    liked_by_me = False
    bookmarked_by_me = False
    if viewer:
        liked = await supabase.select(
            "likes",
            columns="id",
            filters={"article_id": f"eq.{article['id']}", "user_id": f"eq.{viewer.user_id}"},
            user_jwt=viewer.raw_token,
            single=True,
        )
        bookmarked = await supabase.select(
            "bookmarks",
            columns="id",
            filters={"article_id": f"eq.{article['id']}", "user_id": f"eq.{viewer.user_id}"},
            user_jwt=viewer.raw_token,
            single=True,
        )
        liked_by_me = liked is not None
        bookmarked_by_me = bookmarked is not None

    return {
        "article": article,
        "tags": tags,
        "paywalled": paywalled,
        "viewer_state": {"liked": liked_by_me, "bookmarked": bookmarked_by_me},
    }


@router.patch("/{article_id}")
async def update_or_autosave_article(
    article_id: UUID,
    body: ArticleUpdateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    existing = await _ensure_article_owner(supabase, article_id, user)

    # Optimistic concurrency guard against autosave race conditions
    if body.expected_updated_at is not None and existing.get("updated_at"):
        current_dt = datetime.fromisoformat(existing["updated_at"].replace("Z", "+00:00"))
        if abs((current_dt - body.expected_updated_at).total_seconds()) > 1.0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "autosave_conflict",
                    "message": "A newer revision exists. Reload before overwriting.",
                },
            )

    patch: Dict[str, Any] = {"last_autosaved_at": datetime.now(timezone.utc).isoformat()}
    if body.title is not None:
        patch["title"] = strip_plain_text(body.title)[:220]
    if body.subtitle is not None:
        patch["subtitle"] = strip_plain_text(body.subtitle)[:300]
    if body.excerpt is not None:
        patch["excerpt"] = strip_plain_text(body.excerpt)[:500]
    if body.content_markdown is not None:
        patch["content_markdown"] = body.content_markdown
    if body.content_html is not None:
        patch["content_html"] = sanitize_html(body.content_html)
    if body.cover_image_url is not None:
        patch["cover_image_url"] = body.cover_image_url
    if body.category_id is not None:
        patch["category_id"] = str(body.category_id)
    if body.slug is not None:
        patch["slug"] = body.slug
    if body.seo_title is not None:
        patch["seo_title"] = body.seo_title
    if body.seo_description is not None:
        patch["seo_description"] = body.seo_description
    if body.canonical_url is not None:
        patch["canonical_url"] = body.canonical_url
    if body.is_premium is not None:
        patch["is_premium"] = body.is_premium

    md = patch.get("content_markdown", existing.get("content_markdown", ""))
    ht = patch.get("content_html", existing.get("content_html", ""))
    words, mins = compute_reading_metrics(md, ht)
    patch["word_count"] = words
    patch["reading_time_minutes"] = mins

    updated = await supabase.update(
        "articles",
        filters={"id": f"eq.{article_id}"},
        payload=patch,
        user_jwt=user.raw_token,
    )
    article = updated[0] if isinstance(updated, list) and updated else updated

    if body.tags is not None:
        await _sync_article_tags(supabase, str(article_id), body.tags, user.raw_token)

    if body.save_version:
        versions = await supabase.select(
            "article_versions",
            columns="version_number",
            filters={"article_id": f"eq.{article_id}"},
            order="version_number.desc",
            limit=1,
            user_jwt=user.raw_token,
        )
        next_ver = (versions[0]["version_number"] + 1) if versions else 1
        await supabase.insert(
            "article_versions",
            {
                "article_id": str(article_id),
                "editor_id": user.user_id,
                "version_number": next_ver,
                "title": article["title"],
                "subtitle": article.get("subtitle", ""),
                "content_markdown": article.get("content_markdown", ""),
                "content_html": article.get("content_html", ""),
                "change_summary": body.change_summary,
            },
            user_jwt=user.raw_token,
        )

    return {"article": article}


@router.post("/{article_id}/publish")
async def publish_article(
    article_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await _ensure_article_owner(supabase, article_id, user)
    now_iso = datetime.now(timezone.utc).isoformat()
    updated = await supabase.update(
        "articles",
        filters={"id": f"eq.{article_id}"},
        payload={"status": "published", "published_at": now_iso, "scheduled_at": None},
        user_jwt=user.raw_token,
    )
    return {"article": updated[0] if isinstance(updated, list) and updated else updated}


@router.post("/{article_id}/schedule")
async def schedule_article(
    article_id: UUID,
    body: ArticleScheduleRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await _ensure_article_owner(supabase, article_id, user)
    if body.scheduled_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_schedule_time", "message": "Scheduled time must be in the future."},
        )
    updated = await supabase.update(
        "articles",
        filters={"id": f"eq.{article_id}"},
        payload={
            "status": "scheduled",
            "scheduled_at": body.scheduled_at.isoformat(),
            "published_at": None,
        },
        user_jwt=user.raw_token,
    )
    return {"article": updated[0] if isinstance(updated, list) and updated else updated}


@router.post("/{article_id}/unpublish")
async def unpublish_article(
    article_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await _ensure_article_owner(supabase, article_id, user)
    updated = await supabase.update(
        "articles",
        filters={"id": f"eq.{article_id}"},
        payload={"status": "draft", "scheduled_at": None},
        user_jwt=user.raw_token,
    )
    return {"article": updated[0] if isinstance(updated, list) and updated else updated}


@router.post("/{article_id}/archive")
async def archive_article(
    article_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await _ensure_article_owner(supabase, article_id, user)
    updated = await supabase.update(
        "articles",
        filters={"id": f"eq.{article_id}"},
        payload={"status": "archived", "archived_at": datetime.now(timezone.utc).isoformat()},
        user_jwt=user.raw_token,
    )
    return {"article": updated[0] if isinstance(updated, list) and updated else updated}


@router.delete("/{article_id}")
async def delete_article(
    article_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await _ensure_article_owner(supabase, article_id, user)
    await supabase.delete("articles", filters={"id": f"eq.{article_id}"}, user_jwt=user.raw_token)
    return {"deleted": True}


@router.get("/{article_id}/versions")
async def list_article_versions(
    article_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await _ensure_article_owner(supabase, article_id, user)
    versions = await supabase.select(
        "article_versions",
        filters={"article_id": f"eq.{article_id}"},
        order="version_number.desc",
        limit=30,
        user_jwt=user.raw_token,
    )
    return {"items": versions or []}


@router.post("/{article_id}/view")
async def record_view(
    article_id: UUID,
    body: ArticleViewTrackRequest,
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    counted = await supabase.rpc(
        "record_article_view",
        {
            "p_article_id": str(article_id),
            "p_viewer_id": viewer.user_id if viewer else None,
            "p_session_hash": body.session_hash,
            "p_read_seconds": body.read_seconds,
        },
        user_jwt=viewer.raw_token if viewer else None,
    )
    if viewer and body.progress_percent > 0:
        await supabase.insert(
            "reading_history",
            {
                "user_id": viewer.user_id,
                "article_id": str(article_id),
                "progress_percent": body.progress_percent,
                "last_read_at": datetime.now(timezone.utc).isoformat(),
            },
            user_jwt=viewer.raw_token,
            upsert=True,
            on_conflict="user_id,article_id",
        )
    return {"counted": bool(counted)}
