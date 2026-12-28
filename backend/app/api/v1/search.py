"""PostgreSQL-powered search, discovery, trending, and personalized feed endpoints."""

from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import AuthContext, get_current_user, get_optional_user, get_supabase_client
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/search", tags=["search"])

ARTICLE_SUMMARY_COLS = (
    "id,slug,title,subtitle,excerpt,cover_image_url,is_premium,"
    "reading_time_minutes,views_count,likes_count,comments_count,bookmarks_count,published_at,"
    "author:profiles!articles_author_id_fkey(id,username,display_name,avatar_url),"
    "category:categories(id,slug,name,accent_color)"
)


@router.get("")
async def search_platform(
    q: str = Query(default="", max_length=120),
    category: Optional[str] = None,
    tag: Optional[str] = None,
    sort: str = Query(default="relevant", pattern=r"^(relevant|latest|popular)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    offset = (page - 1) * page_size
    article_filters: Dict[str, str] = {"status": "eq.published"}
    cleaned_q = q.strip()

    if cleaned_q:
        # PostgREST websearch full-text search against the GIN-indexed search_vector
        article_filters["search_vector"] = f"wfts(english).{cleaned_q}"

    if category:
        cat = await supabase.select("categories", columns="id", filters={"slug": f"eq.{category}"}, single=True)
        if cat:
            article_filters["category_id"] = f"eq.{cat['id']}"
        else:
            return {"articles": [], "authors": [], "publications": [], "page": page, "page_size": page_size}

    if tag:
        tag_row = await supabase.select("tags", columns="id", filters={"slug": f"eq.{tag}"}, single=True)
        if tag_row:
            links = await supabase.select("article_tags", columns="article_id", filters={"tag_id": f"eq.{tag_row['id']}"})
            ids = [row["article_id"] for row in (links or [])]
            if not ids:
                return {"articles": [], "authors": [], "publications": [], "page": page, "page_size": page_size}
            article_filters["id"] = f"in.({','.join(ids)})"

    order = "published_at.desc"
    if sort == "popular":
        order = "likes_count.desc,views_count.desc,published_at.desc"

    articles = await supabase.select(
        "articles",
        columns=ARTICLE_SUMMARY_COLS,
        filters=article_filters,
        order=order,
        limit=page_size,
        offset=offset,
        user_jwt=viewer.raw_token if viewer else None,
    )

    authors: List[dict] = []
    publications: List[dict] = []
    if cleaned_q:
        authors = (
            await supabase.select(
                "profiles",
                columns="id,username,display_name,bio,avatar_url,followers_count",
                filters={"or": f"(username.ilike.*{cleaned_q}*,display_name.ilike.*{cleaned_q}*)"},
                limit=8,
            )
            or []
        )
        publications = (
            await supabase.select(
                "publications",
                columns="id,slug,name,tagline,logo_url,followers_count",
                filters={"is_active": "eq.true", "or": f"(name.ilike.*{cleaned_q}*,tagline.ilike.*{cleaned_q}*)"},
                limit=8,
            )
            or []
        )

    return {
        "query": cleaned_q,
        "articles": articles or [],
        "authors": authors,
        "publications": publications,
        "page": page,
        "page_size": page_size,
    }


@router.get("/trending")
async def trending_articles(
    limit: int = Query(default=12, ge=1, le=50),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select(
        "articles",
        columns=ARTICLE_SUMMARY_COLS,
        filters={"status": "eq.published"},
        order="likes_count.desc,views_count.desc,published_at.desc",
        limit=limit,
    )
    return {"items": rows or []}


@router.get("/feed")
async def personalized_feed(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    follows = await supabase.select(
        "follows",
        columns="following_id",
        filters={"follower_id": f"eq.{user.user_id}"},
        user_jwt=user.raw_token,
    )
    following_ids = [f["following_id"] for f in (follows or [])]
    offset = (page - 1) * page_size

    filters: Dict[str, str] = {"status": "eq.published"}
    if following_ids:
        filters["author_id"] = f"in.({','.join(following_ids)})"

    rows = await supabase.select(
        "articles",
        columns=ARTICLE_SUMMARY_COLS,
        filters=filters,
        order="published_at.desc",
        limit=page_size,
        offset=offset,
        user_jwt=user.raw_token,
    )
    return {
        "items": rows or [],
        "personalized": bool(following_ids),
        "page": page,
        "page_size": page_size,
    }


@router.get("/categories")
async def list_categories(supabase: SupabaseClient = Depends(get_supabase_client)):
    rows = await supabase.select("categories", order="name.asc")
    return {"items": rows or []}


@router.get("/tags")
async def list_tags(
    limit: int = Query(default=30, ge=1, le=100),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select("tags", order="usage_count.desc,name.asc", limit=limit)
    return {"items": rows or []}
