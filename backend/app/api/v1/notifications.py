"""User notifications endpoints (paired with Supabase Realtime subscriptions)."""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import AuthContext, get_current_user, get_supabase_client
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("")
async def list_notifications(
    unread_only: bool = False,
    limit: int = Query(default=30, ge=1, le=100),
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    filters = {"user_id": f"eq.{user.user_id}"}
    if unread_only:
        filters["is_read"] = "eq.false"
    rows = await supabase.select(
        "notifications",
        filters=filters,
        order="created_at.desc",
        limit=limit,
        user_jwt=user.raw_token,
    )
    unread = [r for r in (rows or []) if not r.get("is_read")]
    return {"items": rows or [], "unread_count": len(unread)}


@router.post("/{notification_id}/read")
async def mark_notification_read(
    notification_id: UUID,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    updated = await supabase.update(
        "notifications",
        filters={"id": f"eq.{notification_id}", "user_id": f"eq.{user.user_id}"},
        payload={"is_read": True, "read_at": datetime.now(timezone.utc).isoformat()},
        user_jwt=user.raw_token,
    )
    return {"notification": updated[0] if isinstance(updated, list) and updated else updated}


@router.post("/read-all")
async def mark_all_notifications_read(
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    await supabase.update(
        "notifications",
        filters={"user_id": f"eq.{user.user_id}", "is_read": "eq.false"},
        payload={"is_read": True, "read_at": datetime.now(timezone.utc).isoformat()},
        user_jwt=user.raw_token,
    )
    return {"marked_all_read": True}
