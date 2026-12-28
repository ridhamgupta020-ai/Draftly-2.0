"""Authentication, onboarding, session, and account lifecycle endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies.auth import AuthContext, get_current_user, get_supabase_client
from app.schemas.common import AccountDeleteRequest, OnboardingRequest, UserSettingsUpdateRequest
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def get_me(
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    profile = await supabase.select(
        "profiles",
        filters={"id": f"eq.{user.user_id}"},
        user_jwt=user.raw_token,
        single=True,
    )
    settings = await supabase.select(
        "user_settings",
        filters={"user_id": f"eq.{user.user_id}"},
        user_jwt=user.raw_token,
        single=True,
    )
    return {
        "user_id": user.user_id,
        "email": user.email,
        "roles": sorted(user.roles),
        "profile": profile,
        "settings": settings,
    }


@router.get("/session")
async def verify_session(user: AuthContext = Depends(get_current_user)):
    return {
        "authenticated": True,
        "user_id": user.user_id,
        "email": user.email,
        "roles": sorted(user.roles),
    }


@router.post("/onboarding")
async def complete_onboarding(
    body: OnboardingRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    existing = await supabase.select(
        "profiles",
        columns="id,username",
        filters={"username": f"eq.{body.username}", "id": f"neq.{user.user_id}"},
        user_jwt=user.raw_token,
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "username_taken", "message": "That username is already taken."},
        )

    updated = await supabase.update(
        "profiles",
        filters={"id": f"eq.{user.user_id}"},
        payload={
            "username": body.username,
            "display_name": body.display_name,
            "bio": body.bio,
            "expertise_tags": body.expertise_tags,
            "is_onboarded": True,
        },
        user_jwt=user.raw_token,
    )

    if body.become_author and "author" not in user.roles and supabase.settings.has_service_role:
        await supabase.insert(
            "user_roles",
            {"user_id": user.user_id, "role": "author", "granted_by": user.user_id},
            use_service_role=True,
            upsert=True,
            on_conflict="user_id,role",
        )

    return {"profile": updated[0] if isinstance(updated, list) and updated else updated}


@router.patch("/settings")
async def update_settings(
    body: UserSettingsUpdateRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    patch = body.model_dump(exclude_none=True)
    if not patch:
        raise HTTPException(status_code=400, detail={"code": "empty_patch", "message": "No settings provided."})
    updated = await supabase.update(
        "user_settings",
        filters={"user_id": f"eq.{user.user_id}"},
        payload=patch,
        user_jwt=user.raw_token,
    )
    return {"settings": updated[0] if isinstance(updated, list) and updated else updated}


@router.delete("/account")
async def delete_account(
    body: AccountDeleteRequest,
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    if body.confirm_phrase.strip().upper() != "DELETE MY ACCOUNT":
        raise HTTPException(
            status_code=400,
            detail={
                "code": "confirmation_mismatch",
                "message": "Type 'DELETE MY ACCOUNT' exactly to confirm deletion.",
            },
        )
    if not supabase.settings.has_service_role:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "account_deletion_unavailable",
                "message": "Account deletion requires server-side SUPABASE_SECRET_KEY configuration.",
            },
        )
    await supabase.insert(
        "audit_logs",
        {
            "actor_id": user.user_id,
            "event_type": "account.deleted",
            "resource_type": "user",
            "resource_id": user.user_id,
        },
        use_service_role=True,
    )
    await supabase.delete_auth_user(user.user_id)
    return {"deleted": True}
