"""AI Writing Assistant routes with rate limits, usage tracking, and graceful degradation."""

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.config import Settings
from app.dependencies.auth import AuthContext, get_app_settings, get_current_user, get_supabase_client
from app.schemas.platform import AIRequest
from app.services.ai_service import AIWritingService
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status")
async def ai_status(settings: Settings = Depends(get_app_settings)):
    return {
        "enabled": settings.is_ai_configured,
        "provider": settings.ai_provider if settings.is_ai_configured else None,
        "model": settings.ai_model or None,
    }


@router.post("/assist")
async def run_ai_assist(
    body: AIRequest,
    request: Request,
    user: AuthContext = Depends(get_current_user),
    settings: Settings = Depends(get_app_settings),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    rate_limiter = request.app.state.ai_rate_limiter
    await rate_limiter.enforce(f"ai:{user.user_id}", limit_override=settings.ai_rate_limit_per_minute)

    service = AIWritingService(settings, supabase.http)
    try:
        result = await service.generate(
            action_type=body.action_type,
            text=body.text,
            tone=body.tone,
            context=body.context,
        )
    except HTTPException as exc:
        if supabase.settings.has_service_role:
            status_label = "unavailable" if exc.status_code == 503 else "error"
            await supabase.insert(
                "ai_usage",
                {
                    "user_id": user.user_id,
                    "action_type": body.action_type,
                    "provider": settings.ai_provider or "unconfigured",
                    "model": settings.ai_model or "none",
                    "status": status_label,
                },
                use_service_role=True,
            )
        raise

    if supabase.settings.has_service_role:
        await supabase.insert(
            "ai_usage",
            {
                "user_id": user.user_id,
                "action_type": body.action_type,
                "provider": result.provider,
                "model": result.model,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "status": "success",
            },
            use_service_role=True,
        )

    return {
        "action_type": body.action_type,
        "output": result.output,
        "provider": result.provider,
        "model": result.model,
        "usage": {
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
        },
    }
