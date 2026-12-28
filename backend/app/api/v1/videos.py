"""Video Creator Studio routes backed by Supabase Storage signed URLs."""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.sanitize import slugify, strip_plain_text
from app.dependencies.auth import AuthContext, get_current_user, get_optional_user, get_supabase_client
from app.schemas.platform import (
    VideoCommentRequest,
    VideoCreateRequest,
    VideoUpdateRequest,
    VideoUploadUrlRequest,
)
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/videos", tags=["videos"])


@router.get("")
async def list_videos(
    mine: bool = False,
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    filters = {}
    if mine:
        if not viewer:
            raise HTTPException(status_code=401, detail={"code": "authentication_required", "message": "Sign in required."})
        filters["creator_id"] = f"eq.{viewer.user_id}"
        order = "updated_at.desc"
    else:
        filters["status"] = "eq.published"
        order = "published_at.desc"

    rows = await supabase.select(
        "videos",
        columns="*,creator:profiles!videos_creator_id_fkey(id,username,display_name,avatar_url)",
        filters=filters,
        order=order,
        limit=40,
        user_jwt=viewer.raw_token if viewer else None,
    )
    return {"items": rows or []}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_video(
    body: VideoCreateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    base_slug = body.slug or slugify(body.title, fallback="video")
    created = await supabase.insert(
        "videos",
        {
            "creator_id": user.user_id,
            "slug": f"{base_slug}-{str(uuid4())[:6]}",
            "title": strip_plain_text(body.title)[:200],
            "description": strip_plain_text(body.description)[:5000],
            "tags": [strip_plain_text(t)[:32] for t in body.tags if t.strip()][:10],
            "thumbnail_url": body.thumbnail_url,
            "duration_seconds": body.duration_seconds,
            "status": "draft",
        },
        user_jwt=user.raw_token,
    )
    return {"video": created[0] if isinstance(created, list) else created}


@router.get("/{video_id_or_slug}")
async def get_video(
    video_id_or_slug: str,
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    is_uuid = False
    try:
        UUID(video_id_or_slug)
        is_uuid = True
    except ValueError:
        is_uuid = False

    video = await supabase.select(
        "videos",
        columns="*,creator:profiles!videos_creator_id_fkey(id,username,display_name,avatar_url)",
        filters={("id" if is_uuid else "slug"): f"eq.{video_id_or_slug}"},
        user_jwt=viewer.raw_token if viewer else None,
        single=True,
    )
    if not video:
        raise HTTPException(status_code=404, detail={"code": "video_not_found", "message": "Video not found."})

    is_owner = viewer is not None and (viewer.user_id == video["creator_id"] or viewer.has_any_role({"admin", "moderator"}))
    if video["status"] != "published" and not is_owner:
        raise HTTPException(status_code=404, detail={"code": "video_not_found", "message": "Video not found."})

    assets = await supabase.select(
        "video_assets",
        filters={"video_id": f"eq.{video['id']}"},
        order="created_at.desc",
        limit=1,
        user_jwt=viewer.raw_token if viewer else None,
    )
    playback_url = None
    if assets and supabase.settings.has_service_role:
        signed = await supabase.create_signed_download_url(
            assets[0]["storage_bucket"],
            assets[0]["storage_path"],
            expires_in=3600,
            use_service_role=True,
        )
        signed_path = signed.get("signedURL") or signed.get("signedUrl")
        if signed_path:
            playback_url = (
                signed_path
                if signed_path.startswith("http")
                else f"{supabase.settings.supabase_url}/storage/v1{signed_path}"
            )

    return {
        "video": video,
        "playback_url": playback_url,
        "playback_mode": "direct_mp4_webm",
        "asset": assets[0] if assets else None,
    }


@router.post("/{video_id}/upload-url")
async def create_video_upload_url(
    video_id: UUID,
    body: VideoUploadUrlRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    video = await supabase.select("videos", filters={"id": f"eq.{video_id}"}, user_jwt=user.raw_token, single=True)
    if not video or video["creator_id"] != user.user_id:
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Not authorized for this video."})

    safe_ext = body.filename.rsplit(".", 1)[-1].lower()
    if safe_ext not in {"mp4", "webm", "mov"}:
        raise HTTPException(status_code=400, detail={"code": "invalid_file_type", "message": "Only mp4, webm, or mov supported."})

    object_path = f"{user.user_id}/{video_id}/{uuid4().hex}.{safe_ext}"
    signed = await supabase.create_signed_upload_url("videos", object_path, user_jwt=user.raw_token)
    asset = await supabase.insert(
        "video_assets",
        {
            "video_id": str(video_id),
            "owner_id": user.user_id,
            "storage_bucket": "videos",
            "storage_path": object_path,
            "mime_type": body.mime_type,
            "file_size_bytes": body.file_size_bytes,
            "is_primary": True,
        },
        user_jwt=user.raw_token,
    )
    return {"upload": signed, "storage_path": object_path, "asset": asset[0] if isinstance(asset, list) else asset}


@router.patch("/{video_id}")
async def update_video(
    video_id: UUID,
    body: VideoUpdateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    patch = body.model_dump(exclude_none=True)
    updated = await supabase.update(
        "videos",
        filters={"id": f"eq.{video_id}", "creator_id": f"eq.{user.user_id}"},
        payload=patch,
        user_jwt=user.raw_token,
    )
    if not updated:
        raise HTTPException(status_code=404, detail={"code": "video_not_found", "message": "Video not found."})
    return {"video": updated[0] if isinstance(updated, list) else updated}


@router.post("/{video_id}/publish")
async def publish_video(
    video_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    updated = await supabase.update(
        "videos",
        filters={"id": f"eq.{video_id}", "creator_id": f"eq.{user.user_id}"},
        payload={"status": "published", "published_at": datetime.now(timezone.utc).isoformat()},
        user_jwt=user.raw_token,
    )
    if not updated:
        raise HTTPException(status_code=404, detail={"code": "video_not_found", "message": "Video not found."})
    return {"video": updated[0] if isinstance(updated, list) else updated}


@router.post("/{video_id}/unpublish")
async def unpublish_video(
    video_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    updated = await supabase.update(
        "videos",
        filters={"id": f"eq.{video_id}", "creator_id": f"eq.{user.user_id}"},
        payload={"status": "draft"},
        user_jwt=user.raw_token,
    )
    if not updated:
        raise HTTPException(status_code=404, detail={"code": "video_not_found", "message": "Video not found."})
    return {"video": updated[0] if isinstance(updated, list) else updated}


@router.post("/{video_id}/like")
async def like_video(
    video_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await supabase.insert(
        "video_likes",
        {"video_id": str(video_id), "user_id": user.user_id},
        user_jwt=user.raw_token,
        upsert=True,
        on_conflict="video_id,user_id",
    )
    return {"liked": True}


@router.get("/{video_id}/comments")
async def list_video_comments(video_id: UUID, supabase: SupabaseClient = Depends(get_supabase_client)):
    rows = await supabase.select(
        "video_comments",
        columns="id,video_id,author_id,parent_id,body,created_at,author:profiles!video_comments_author_id_fkey(id,username,display_name,avatar_url)",
        filters={"video_id": f"eq.{video_id}", "is_deleted": "eq.false"},
        order="created_at.asc",
    )
    return {"items": rows or []}


@router.post("/{video_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_video_comment(
    video_id: UUID,
    body: VideoCommentRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    created = await supabase.insert(
        "video_comments",
        {
            "video_id": str(video_id),
            "author_id": user.user_id,
            "parent_id": str(body.parent_id) if body.parent_id else None,
            "body": strip_plain_text(body.body),
        },
        user_jwt=user.raw_token,
    )
    return {"comment": created[0] if isinstance(created, list) else created}
