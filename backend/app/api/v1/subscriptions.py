"""Provider-independent subscription foundation (strictly no Razorpay)."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings
from app.dependencies.auth import AuthContext, get_app_settings, get_current_user, get_supabase_client
from app.schemas.platform import SubscriptionSubscribeRequest
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/subscriptions", tags=["subscriptions"])


@router.get("/plans")
async def list_plans(
    settings: Settings = Depends(get_app_settings),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    plans = await supabase.select(
        "subscription_plans",
        filters={"is_active": "eq.true"},
        order="price_cents.asc",
    )
    return {
        "payments_enabled": settings.payments_enabled,
        "payment_status_message": (
            "Payment collection is currently disabled until an approved payment provider is configured."
            if not settings.payments_enabled
            else "Payment provider configured."
        ),
        "plans": plans or [],
    }


@router.get("/me")
async def my_subscription(
    settings: Settings = Depends(get_app_settings),
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    subs = await supabase.select(
        "subscriptions",
        columns="*,plan:subscription_plans(id,code,name,price_cents,currency,billing_interval,features)",
        filters={"user_id": f"eq.{user.user_id}"},
        order="created_at.desc",
        limit=1,
        user_jwt=user.raw_token,
    )
    entitlements = await supabase.select(
        "subscription_entitlements",
        filters={"user_id": f"eq.{user.user_id}", "is_active": "eq.true"},
        user_jwt=user.raw_token,
    )
    return {
        "payments_enabled": settings.payments_enabled,
        "subscription": subs[0] if subs else None,
        "entitlements": entitlements or [],
    }


@router.post("/checkout")
async def start_subscription_checkout(
    body: SubscriptionSubscribeRequest,
    settings: Settings = Depends(get_app_settings),
    user: AuthContext = Depends(get_current_user),
):
    # Strictly prohibit client-side paid entitlement activation and unavailable billing
    if not settings.payments_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "payments_unavailable",
                "message": (
                    f"Paid checkout for plan '{body.plan_code}' is unavailable because payment "
                    "collection is disabled until a payment provider is separately approved."
                ),
            },
        )
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail={"code": "provider_not_configured", "message": "No payment gateway is configured."},
    )
