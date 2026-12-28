"""Community routes: comments, likes, bookmarks, follows, and content reports."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.sanitize import strip_plain_text
from app.dependencies.auth import AuthContext, get_current_user, get_optional_user, get_supabase_client
from app.schemas.editorial import BookmarkRequest, CommentCreateRequest, CommentUpdateRequest
from app.schemas.platform import ContentReportCreateRequest
from app.services.supabase_client import SupabaseClient

comments_router = APIRouter(prefix="/comments", tags=["comments"])
likes_router = APIRouter(prefix="/likes", tags=["likes"])
bookmarks_router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])
follows_router = APIRouter(prefix="/follows", tags=["follows"])
reports_router = APIRouter(prefix="/reports", tags=["reports"])


@comments_router.get("/article/{article_id}")
async def list_article_comments(
    article_id: UUID,
    viewer: Optional[AuthContext] = Depends(get_optional_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select(
        "comments",
        columns="id,article_id,author_id,parent_id,body,is_edited,is_deleted,created_at,updated_at,author:profiles!comments_author_id_fkey(id,username,display_name,avatar_url)",
        filters={"article_id": f"eq.{article_id}"},
        order="created_at.asc",
        user_jwt=viewer.raw_token if viewer else None,
    )
    return {"items": rows or []}


@comments_router.post("", status_code=status.HTTP_201_CREATED)
async def create_comment(
    body: CommentCreateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    cleaned_body = strip_plain_text(body.body)
    if not cleaned_body:
        raise HTTPException(status_code=400, detail={"code": "empty_comment", "message": "Comment cannot be empty."})

    created = await supabase.insert(
        "comments",
        {
            "article_id": str(body.article_id),
            "author_id": user.user_id,
            "parent_id": str(body.parent_id) if body.parent_id else None,
            "body": cleaned_body,
        },
        user_jwt=user.raw_token,
    )
    comment = created[0] if isinstance(created, list) and created else created

    # Notify article author if service role configured
    if supabase.settings.has_service_role:
        art = await supabase.select(
            "articles",
            columns="author_id,title,slug",
            filters={"id": f"eq.{body.article_id}"},
            use_service_role=True,
            single=True,
        )
        if art and art["author_id"] != user.user_id:
            await supabase.insert(
                "notifications",
                {
                    "user_id": art["author_id"],
                    "actor_id": user.user_id,
                    "type": "comment_reply" if body.parent_id else "comment",
                    "title": "New comment on your story",
                    "message": f'Someone commented on "{art["title"]}".',
                    "action_url": f"/articles/{art['slug']}",
                },
                use_service_role=True,
            )

    return {"comment": comment}


@comments_router.patch("/{comment_id}")
async def update_comment(
    comment_id: UUID,
    body: CommentUpdateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    existing = await supabase.select("comments", filters={"id": f"eq.{comment_id}"}, user_jwt=user.raw_token, single=True)
    if not existing:
        raise HTTPException(status_code=404, detail={"code": "comment_not_found", "message": "Comment not found."})
    if existing["author_id"] != user.user_id:
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Cannot edit another user's comment."})
    updated = await supabase.update(
        "comments",
        filters={"id": f"eq.{comment_id}"},
        payload={"body": strip_plain_text(body.body), "is_edited": True},
        user_jwt=user.raw_token,
    )
    return {"comment": updated[0] if isinstance(updated, list) and updated else updated}


@comments_router.delete("/{comment_id}")
async def delete_comment(
    comment_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    existing = await supabase.select("comments", filters={"id": f"eq.{comment_id}"}, user_jwt=user.raw_token, single=True)
    if not existing:
        raise HTTPException(status_code=404, detail={"code": "comment_not_found", "message": "Comment not found."})
    if existing["author_id"] != user.user_id and not user.has_any_role({"admin", "moderator"}):
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Not allowed to delete this comment."})
    await supabase.update(
        "comments",
        filters={"id": f"eq.{comment_id}"},
        payload={"body": "[deleted]", "is_deleted": True},
        user_jwt=user.raw_token,
    )
    return {"deleted": True}


@likes_router.post("/articles/{article_id}")
async def like_article(
    article_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await supabase.insert(
        "likes",
        {"article_id": str(article_id), "user_id": user.user_id},
        user_jwt=user.raw_token,
        upsert=True,
        on_conflict="article_id,user_id",
    )
    return {"liked": True}


@likes_router.delete("/articles/{article_id}")
async def unlike_article(
    article_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await supabase.delete(
        "likes",
        filters={"article_id": f"eq.{article_id}", "user_id": f"eq.{user.user_id}"},
        user_jwt=user.raw_token,
    )
    return {"liked": False}


@bookmarks_router.get("")
async def list_bookmarks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select(
        "bookmarks",
        columns=(
            "id,note,created_at,"
            "article:articles(id,slug,title,subtitle,excerpt,cover_image_url,reading_time_minutes,published_at,"
            "author:profiles!articles_author_id_fkey(id,username,display_name,avatar_url))"
        ),
        filters={"user_id": f"eq.{user.user_id}"},
        order="created_at.desc",
        limit=page_size,
        offset=(page - 1) * page_size,
        user_jwt=user.raw_token,
    )
    return {"items": rows or [], "page": page, "page_size": page_size}


@bookmarks_router.post("")
async def add_bookmark(
    body: BookmarkRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    created = await supabase.insert(
        "bookmarks",
        {"article_id": str(body.article_id), "user_id": user.user_id, "note": strip_plain_text(body.note)},
        user_jwt=user.raw_token,
        upsert=True,
        on_conflict="article_id,user_id",
    )
    return {"bookmark": created[0] if isinstance(created, list) and created else created}


@bookmarks_router.delete("/{article_id}")
async def remove_bookmark(
    article_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await supabase.delete(
        "bookmarks",
        filters={"article_id": f"eq.{article_id}", "user_id": f"eq.{user.user_id}"},
        user_jwt=user.raw_token,
    )
    return {"bookmarked": False}


@follows_router.post("/{target_user_id}")
async def follow_author(
    target_user_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    if str(target_user_id) == user.user_id:
        raise HTTPException(status_code=400, detail={"code": "self_follow", "message": "Cannot follow yourself."})
    await supabase.insert(
        "follows",
        {"follower_id": user.user_id, "following_id": str(target_user_id)},
        user_jwt=user.raw_token,
        upsert=True,
        on_conflict="follower_id,following_id",
    )
    return {"following": True}


@follows_router.delete("/{target_user_id}")
async def unfollow_author(
    target_user_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await supabase.delete(
        "follows",
        filters={"follower_id": f"eq.{user.user_id}", "following_id": f"eq.{target_user_id}"},
        user_jwt=user.raw_token,
    )
    return {"following": False}


@follows_router.get("/{target_user_id}/followers")
async def get_followers(
    target_user_id: UUID,
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select(
        "follows",
        columns="created_at,follower:profiles!follows_follower_id_fkey(id,username,display_name,bio,avatar_url)",
        filters={"following_id": f"eq.{target_user_id}"},
        order="created_at.desc",
        limit=100,
    )
    return {"items": rows or []}


@follows_router.get("/{target_user_id}/following")
async def get_following(
    target_user_id: UUID,
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select(
        "follows",
        columns="created_at,following:profiles!follows_following_id_fkey(id,username,display_name,bio,avatar_url)",
        filters={"follower_id": f"eq.{target_user_id}"},
        order="created_at.desc",
        limit=100,
    )
    return {"items": rows or []}


@reports_router.post("", status_code=status.HTTP_201_CREATED)
async def create_content_report(
    body: ContentReportCreateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    created = await supabase.insert(
        "content_reports",
        {
            "reporter_id": user.user_id,
            "target_type": body.target_type,
            "target_id": str(body.target_id),
            "reason": strip_plain_text(body.reason),
            "details": strip_plain_text(body.details),
        },
        user_jwt=user.raw_token,
    )
    return {"report": created[0] if isinstance(created, list) and created else created}
