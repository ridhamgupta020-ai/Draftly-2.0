"""User profile, public author pages, and user blocking endpoints."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.sanitize import strip_plain_text
from app.dependencies.auth import (
    AuthContext,
    get_current_user,
    get_optional_user,
    get_supabase_client,
)
from app.schemas.common import BlockUserRequest, ProfileUpdateRequest
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("/me")
async def get_my_profile(
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    profile = await supabase.select(
        "profiles",
        filters={"id": f"eq.{user.user_id}"},
        user_jwt=user.raw_token,
        single=True,
    )
    if not profile:
        raise HTTPException(status_code=404, detail={"code": "profile_not_found", "message": "Profile not found."})
    return {"profile": profile}


@router.patch("/me")
async def update_my_profile(
    body: ProfileUpdateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    patch = body.model_dump(exclude_none=True)
    if not patch:
        raise HTTPException(status_code=400, detail={"code": "empty_patch", "message": "No profile fields provided."})
    if "display_name" in patch:
        patch["display_name"] = strip_plain_text(patch["display_name"])[:80]
    if "bio" in patch:
        patch["bio"] = strip_plain_text(patch["bio"])[:400]

    updated = await supabase.update(
        "profiles",
        filters={"id": f"eq.{user.user_id}"},
        payload=patch,
        user_jwt=user.raw_token,
    )
    return {"profile": updated[0] if isinstance(updated, list) and updated else updated}


@router.get("/blocks/list")
async def list_blocked_users(
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select(
        "blocked_users",
        columns="id,blocked_id,reason,created_at,blocked:profiles!blocked_users_blocked_id_fkey(id,username,display_name,avatar_url)",
        filters={"blocker_id": f"eq.{user.user_id}"},
        order="created_at.desc",
        user_jwt=user.raw_token,
    )
    return {"items": rows or []}


@router.post("/blocks")
async def block_user(
    body: BlockUserRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    if str(body.blocked_id) == user.user_id:
        raise HTTPException(status_code=400, detail={"code": "invalid_block", "message": "You cannot block yourself."})
    created = await supabase.insert(
        "blocked_users",
        {"blocker_id": user.user_id, "blocked_id": str(body.blocked_id), "reason": body.reason},
        user_jwt=user.raw_token,
        upsert=True,
        on_conflict="blocker_id,blocked_id",
    )
    return {"block": created[0] if isinstance(created, list) and created else created}


@router.delete("/blocks/{blocked_id}")
async def unblock_user(
    blocked_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await supabase.delete(
        "blocked_users",
        filters={"blocker_id": f"eq.{user.user_id}", "blocked_id": f"eq.{blocked_id}"},
        user_jwt=user.raw_token,
    )
    return {"unblocked": True}


@router.get("/{username}")
async def get_public_profile(
    username: str,
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    profile = await supabase.select(
        "profiles",
        columns="id,username,display_name,bio,avatar_url,cover_url,website_url,location,expertise_tags,followers_count,following_count,created_at",
        filters={"username": f"eq.{username}"},
        user_jwt=viewer.raw_token if viewer else None,
        single=True,
    )
    if not profile:
        raise HTTPException(status_code=404, detail={"code": "profile_not_found", "message": "Author not found."})

    is_following = False
    if viewer and viewer.user_id != profile["id"]:
        follow_row = await supabase.select(
            "follows",
            columns="id",
            filters={"follower_id": f"eq.{viewer.user_id}", "following_id": f"eq.{profile['id']}"},
            user_jwt=viewer.raw_token,
            single=True,
        )
        is_following = follow_row is not None

    return {"profile": profile, "is_following": is_following}


@router.get("/{username}/articles")
async def get_author_published_articles(
    username: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    profile = await supabase.select(
        "profiles",
        columns="id,username,display_name,avatar_url",
        filters={"username": f"eq.{username}"},
        single=True,
    )
    if not profile:
        raise HTTPException(status_code=404, detail={"code": "profile_not_found", "message": "Author not found."})

    offset = (page - 1) * page_size
    articles = await supabase.select(
        "articles",
        columns="id,slug,title,subtitle,excerpt,cover_image_url,is_premium,reading_time_minutes,likes_count,comments_count,views_count,published_at,category:categories(id,name,slug)",
        filters={"author_id": f"eq.{profile['id']}", "status": "eq.published"},
        order="published_at.desc",
        limit=page_size,
        offset=offset,
        user_jwt=viewer.raw_token if viewer else None,
    )
    return {"author": profile, "items": articles or [], "page": page, "page_size": page_size}
