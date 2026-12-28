"""Protected Administrator and Moderator routes.

Authorization is enforced exclusively via server-verified roles from user_roles.
"""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.dependencies.auth import AuthContext, get_supabase_client, require_roles
from app.schemas.platform import (
    AdminRoleUpdateRequest,
    AdminSuspendUserRequest,
    ModerationActionRequest,
)
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
async def admin_overview(
    user: AuthContext = Depends(require_roles("admin", "moderator")),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    profiles = await supabase.select("profiles", columns="id,is_suspended", user_jwt=user.raw_token) or []
    articles = await supabase.select("articles", columns="id,status", user_jwt=user.raw_token) or []
    videos = await supabase.select("videos", columns="id,status", user_jwt=user.raw_token) or []
    reports = await supabase.select("content_reports", columns="id,status", user_jwt=user.raw_token) or []
    subscriptions = (
        await supabase.select("subscriptions", columns="id,status", user_jwt=user.raw_token) or []
        if user.has_any_role({"admin"})
        else []
    )
    return {
        "users": {
            "total": len(profiles),
            "active": sum(1 for p in profiles if not p.get("is_suspended")),
            "suspended": sum(1 for p in profiles if p.get("is_suspended")),
        },
        "articles": {
            "total": len(articles),
            "published": sum(1 for a in articles if a.get("status") == "published"),
            "draft": sum(1 for a in articles if a.get("status") == "draft"),
            "scheduled": sum(1 for a in articles if a.get("status") == "scheduled"),
        },
        "videos": {
            "total": len(videos),
            "published": sum(1 for v in videos if v.get("status") == "published"),
        },
        "reports": {
            "total": len(reports),
            "open": sum(1 for r in reports if r.get("status") == "open"),
        },
        "subscriptions": {
            "total": len(subscriptions),
            "active": sum(1 for s in subscriptions if s.get("status") == "active"),
        },
    }


@router.get("/users")
async def admin_list_users(
    limit: int = Query(default=50, ge=1, le=200),
    user: AuthContext = Depends(require_roles("admin", "moderator")),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    users = await supabase.select(
        "profiles",
        columns="id,username,display_name,is_onboarded,is_suspended,followers_count,created_at",
        order="created_at.desc",
        limit=limit,
        user_jwt=user.raw_token,
    )
    roles = await supabase.select("user_roles", columns="user_id,role", user_jwt=user.raw_token) or []
    role_map = {}
    for r in roles:
        role_map.setdefault(r["user_id"], []).append(r["role"])
    for u in users or []:
        u["roles"] = role_map.get(u["id"], ["reader"])
    return {"items": users or []}


@router.post("/users/{target_user_id}/roles")
async def admin_update_user_role(
    target_user_id: UUID,
    body: AdminRoleUpdateRequest,
    user: AuthContext = Depends(require_roles("admin")),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    if str(target_user_id) == user.user_id and body.role == "admin" and body.action == "revoke":
        raise HTTPException(status_code=400, detail={"code": "self_demotion_blocked", "message": "Cannot revoke your own admin role."})

    if body.action == "grant":
        await supabase.insert(
            "user_roles",
            {"user_id": str(target_user_id), "role": body.role, "granted_by": user.user_id},
            user_jwt=user.raw_token,
            upsert=True,
            on_conflict="user_id,role",
        )
    else:
        await supabase.delete(
            "user_roles",
            filters={"user_id": f"eq.{target_user_id}", "role": f"eq.{body.role}"},
            user_jwt=user.raw_token,
        )

    if supabase.settings.has_service_role:
        await supabase.insert(
            "audit_logs",
            {
                "actor_id": user.user_id,
                "event_type": f"admin.role_{body.action}",
                "resource_type": "user",
                "resource_id": str(target_user_id),
                "metadata": {"role": body.role},
            },
            use_service_role=True,
        )
    return {"updated": True, "user_id": str(target_user_id), "role": body.role, "action": body.action}


@router.post("/users/{target_user_id}/suspend")
async def admin_suspend_user(
    target_user_id: UUID,
    body: AdminSuspendUserRequest,
    user: AuthContext = Depends(require_roles("admin", "moderator")),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    if str(target_user_id) == user.user_id:
        raise HTTPException(status_code=400, detail={"code": "self_suspend_blocked", "message": "Cannot suspend yourself."})
    if not supabase.settings.has_service_role:
        raise HTTPException(status_code=503, detail={"code": "service_role_unconfigured", "message": "Suspension requires SUPABASE_SECRET_KEY."})

    updated = await supabase.update(
        "profiles",
        filters={"id": f"eq.{target_user_id}"},
        payload={"is_suspended": body.is_suspended},
        use_service_role=True,
    )
    await supabase.insert(
        "audit_logs",
        {
            "actor_id": user.user_id,
            "event_type": "admin.user_suspension",
            "resource_type": "user",
            "resource_id": str(target_user_id),
            "metadata": {"is_suspended": body.is_suspended, "reason": body.reason},
        },
        use_service_role=True,
    )
    return {"profile": updated[0] if isinstance(updated, list) and updated else updated}


@router.get("/reports")
async def list_reports(
    status_filter: str = Query(default="open", pattern=r"^(open|reviewing|resolved|dismissed|all)$"),
    user: AuthContext = Depends(require_roles("admin", "moderator")),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    filters = {} if status_filter == "all" else {"status": f"eq.{status_filter}"}
    rows = await supabase.select(
        "content_reports",
        filters=filters,
        order="created_at.desc",
        limit=100,
        user_jwt=user.raw_token,
    )
    return {"items": rows or []}


@router.post("/moderation/actions")
async def execute_moderation_action(
    body: ModerationActionRequest,
    user: AuthContext = Depends(require_roles("admin", "moderator")),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    action_row = await supabase.insert(
        "moderation_actions",
        {
            "moderator_id": user.user_id,
            "target_type": body.target_type,
            "target_id": str(body.target_id),
            "action": body.action,
            "reason": body.reason,
            "report_id": str(body.report_id) if body.report_id else None,
        },
        user_jwt=user.raw_token,
    )
    if body.report_id and body.report_status:
        await supabase.update(
            "content_reports",
            filters={"id": f"eq.{body.report_id}"},
            payload={
                "status": body.report_status,
                "resolved_by": user.user_id,
                "resolved_at": datetime.now(timezone.utc).isoformat(),
            },
            user_jwt=user.raw_token,
        )
    if body.action == "archive_article" and body.target_type == "article":
        await supabase.update(
            "articles",
            filters={"id": f"eq.{body.target_id}"},
            payload={"status": "archived", "archived_at": datetime.now(timezone.utc).isoformat()},
            user_jwt=user.raw_token,
        )
    elif body.action == "archive_video" and body.target_type == "video":
        await supabase.update(
            "videos",
            filters={"id": f"eq.{body.target_id}"},
            payload={"status": "archived"},
            user_jwt=user.raw_token,
        )

    return {"moderation_action": action_row[0] if isinstance(action_row, list) else action_row}


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    user: AuthContext = Depends(require_roles("admin")),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rows = await supabase.select(
        "audit_logs",
        order="created_at.desc",
        limit=limit,
        user_jwt=user.raw_token,
    )
    return {"items": rows or []}
