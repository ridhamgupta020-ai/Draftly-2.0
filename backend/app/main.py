"""Draftly 2.0 FastAPI application factory and router wiring."""

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.seo import router as seo_router
from app.api.v1.admin import router as admin_router
from app.api.v1.ai import router as ai_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.articles import router as articles_router
from app.api.v1.auth import router as auth_router
from app.api.v1.community import (
    bookmarks_router,
    comments_router,
    follows_router,
    likes_router,
    reports_router,
)
from app.api.v1.notifications import router as notifications_router
from app.api.v1.profiles import router as profiles_router
from app.api.v1.publications import router as publications_router
from app.api.v1.search import router as search_router
from app.api.v1.subscriptions import router as subscriptions_router
from app.api.v1.videos import router as videos_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.security import SupabaseJWTVerifier
from app.middleware.security_headers import SecurityAndTimeoutMiddleware
from app.services.supabase_client import SupabaseClient


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    configure_logging("INFO" if settings.app_env == "production" else "DEBUG")

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=5.0),
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
        )
        app_instance.state.http_client = http_client
        app_instance.state.supabase_client = SupabaseClient(settings, http_client=http_client)
        app_instance.state.jwt_verifier = SupabaseJWTVerifier(settings)
        yield
        await http_client.aclose()

    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        description="Draftly 2.0 — Modern blogging, digital publishing, and creator platform API.",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.global_rate_limiter = SlidingWindowRateLimiter(
        max_requests=settings.rate_limit_requests_per_minute, window_seconds=60
    )
    app.state.ai_rate_limiter = SlidingWindowRateLimiter(
        max_requests=settings.ai_rate_limit_per_minute, window_seconds=60
    )
    # Also initialize default clients immediately so tests without lifespan context work seamlessly
    default_http = httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=5.0))
    app.state.http_client = default_http
    app.state.supabase_client = SupabaseClient(settings, http_client=default_http)
    app.state.jwt_verifier = SupabaseJWTVerifier(settings)

    app.add_middleware(
        SecurityAndTimeoutMiddleware,
        settings=settings,
        rate_limiter=app.state.global_rate_limiter,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    register_exception_handlers(app)

    app.include_router(seo_router)

    prefix = settings.api_v1_prefix
    for r in (
        auth_router,
        profiles_router,
        articles_router,
        comments_router,
        likes_router,
        bookmarks_router,
        follows_router,
        reports_router,
        search_router,
        notifications_router,
        analytics_router,
        publications_router,
        subscriptions_router,
        videos_router,
        ai_router,
        admin_router,
    ):
        app.include_router(r, prefix=prefix)

    return app


app = create_app()
