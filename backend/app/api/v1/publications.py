"""Publications creation, membership, article submission, and analytics routes."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.sanitize import slugify, strip_plain_text
from app.dependencies.auth import AuthContext, get_current_user, get_optional_user, get_supabase_client
from app.schemas.platform import (
    PublicationCreateRequest,
    PublicationInviteRequest,
    PublicationReviewSubmissionRequest,
    PublicationSubmitArticleRequest,
    PublicationUpdateRequest,
)
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/publications", tags=["publications"])


@router.get("")
async def list_publications(supabase: SupabaseClient = Depends(get_supabase_client)):
    rows = await supabase.select(
        "publications",
        columns="id,slug,name,tagline,description,logo_url,cover_url,followers_count,created_at,owner:profiles!publications_owner_id_fkey(id,username,display_name,avatar_url)",
        filters={"is_active": "eq.true"},
        order="followers_count.desc,created_at.desc",
        limit=50,
    )
    return {"items": rows or []}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_publication(
    body: PublicationCreateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    base_slug = body.slug or slugify(body.name, fallback="publication")
    pub_slug = f"{base_slug}-{str(uuid4())[:5]}"
    created = await supabase.insert(
        "publications",
        {
            "owner_id": user.user_id,
            "slug": pub_slug,
            "name": strip_plain_text(body.name)[:100],
            "tagline": strip_plain_text(body.tagline)[:180],
            "description": strip_plain_text(body.description)[:2000],
            "logo_url": body.logo_url,
            "cover_url": body.cover_url,
        },
        user_jwt=user.raw_token,
    )
    pub = created[0] if isinstance(created, list) else created
    await supabase.insert(
        "publication_members",
        {
            "publication_id": pub["id"],
            "user_id": user.user_id,
            "role": "owner",
            "invited_by": user.user_id,
            "accepted_at": datetime.now(timezone.utc).isoformat(),
        },
        user_jwt=user.raw_token,
    )
    return {"publication": pub}


@router.get("/{slug}")
async def get_publication(
    slug: str,
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    pub = await supabase.select(
        "publications",
        columns="*,owner:profiles!publications_owner_id_fkey(id,username,display_name,avatar_url)",
        filters={"slug": f"eq.{slug}"},
        user_jwt=viewer.raw_token if viewer else None,
        single=True,
    )
    if not pub:
        raise HTTPException(status_code=404, detail={"code": "publication_not_found", "message": "Publication not found."})

    submissions = await supabase.select(
        "publication_articles",
        columns="id,status,article:articles(id,slug,title,subtitle,cover_image_url,reading_time_minutes,published_at,author:profiles!articles_author_id_fkey(id,username,display_name))",
        filters={"publication_id": f"eq.{pub['id']}", "status": "eq.approved"},
        order="created_at.desc",
        user_jwt=viewer.raw_token if viewer else None,
    )
    return {"publication": pub, "articles": submissions or []}


@router.patch("/{publication_id}")
async def update_publication(
    publication_id: UUID,
    body: PublicationUpdateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    patch = body.model_dump(exclude_none=True)
    if not patch:
        raise HTTPException(status_code=400, detail={"code": "empty_patch", "message": "No fields provided."})
    updated = await supabase.update(
        "publications",
        filters={"id": f"eq.{publication_id}"},
        payload=patch,
        user_jwt=user.raw_token,
    )
    if not updated:
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Not allowed to edit this publication."})
    return {"publication": updated[0] if isinstance(updated, list) else updated}


@router.post("/{publication_id}/invite")
async def invite_member(
    publication_id: UUID,
    body: PublicationInviteRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    created = await supabase.insert(
        "publication_members",
        {
            "publication_id": str(publication_id),
            "user_id": str(body.user_id),
            "role": body.role,
            "invited_by": user.user_id,
        },
        user_jwt=user.raw_token,
        upsert=True,
        on_conflict="publication_id,user_id",
    )
    return {"member": created[0] if isinstance(created, list) and created else created}


@router.post("/{publication_id}/submit")
async def submit_article_to_publication(
    publication_id: UUID,
    body: PublicationSubmitArticleRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    created = await supabase.insert(
        "publication_articles",
        {
            "publication_id": str(publication_id),
            "article_id": str(body.article_id),
            "submitted_by": user.user_id,
            "status": "pending",
        },
        user_jwt=user.raw_token,
    )
    return {"submission": created[0] if isinstance(created, list) and created else created}


@router.post("/{publication_id}/submissions/{submission_id}/review")
async def review_publication_submission(
    publication_id: UUID,
    submission_id: UUID,
    body: PublicationReviewSubmissionRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    updated = await supabase.update(
        "publication_articles",
        filters={"id": f"eq.{submission_id}", "publication_id": f"eq.{publication_id}"},
        payload={"status": body.status, "review_note": body.review_note, "reviewed_by": user.user_id},
        user_jwt=user.raw_token,
    )
    if not updated:
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Only publication editors can review submissions."})
    return {"submission": updated[0] if isinstance(updated, list) else updated}


@router.post("/{publication_id}/follow")
async def follow_publication(
    publication_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await supabase.insert(
        "publication_followers",
        {"publication_id": str(publication_id), "user_id": user.user_id},
        user_jwt=user.raw_token,
        upsert=True,
        on_conflict="publication_id,user_id",
    )
    return {"following": True}
