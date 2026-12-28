"""Application configuration for Draftly 2.0 FastAPI backend."""

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="Draftly 2.0", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    api_v1_prefix: str = "/api/v1"

    supabase_url: str = Field(
        default="https://jzkrcbgihfisoscucjqz.supabase.co",
        alias="SUPABASE_URL",
    )
    supabase_publishable_key: str = Field(
        default="sb_publishable_gGQphbaUfF-kN_-fwR4pnw_uo831yog",
        alias="SUPABASE_PUBLISHABLE_KEY",
    )
    supabase_jwks_url: str = Field(
        default="https://jzkrcbgihfisoscucjqz.supabase.co/auth/v1/.well-known/jwks.json",
        alias="SUPABASE_JWKS_URL",
    )
    supabase_secret_key: str = Field(default="", alias="SUPABASE_SECRET_KEY")
    database_url: str = Field(default="", alias="DATABASE_URL")

    frontend_url: str = Field(default="", alias="FRONTEND_URL")
    cors_allowed_origins: str = Field(default="", alias="CORS_ALLOWED_ORIGINS")

    ai_provider: str = Field(default="", alias="AI_PROVIDER")
    ai_api_key: str = Field(default="", alias="AI_API_KEY")
    ai_model: str = Field(default="", alias="AI_MODEL")

    payments_enabled: bool = Field(default=False, alias="PAYMENTS_ENABLED")

    request_timeout_seconds: float = 30.0
    rate_limit_requests_per_minute: int = 120
    ai_rate_limit_per_minute: int = 15
    max_video_upload_bytes: int = 262_144_000  # 250 MB
    max_image_upload_bytes: int = 15_728_640   # 15 MB

    @field_validator("supabase_url", "supabase_jwks_url", mode="before")
    @classmethod
    def strip_trailing_slash(cls, v: str) -> str:
        return (v or "").strip().rstrip("/")

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url}/auth/v1"

    @property
    def jwt_audience(self) -> str:
        return "authenticated"

    @property
    def cors_origins_list(self) -> List[str]:
        origins: List[str] = []
        if self.cors_allowed_origins:
            origins.extend(
                [o.strip().rstrip("/") for o in self.cors_allowed_origins.split(",") if o.strip()]
            )
        if self.frontend_url:
            cleaned = self.frontend_url.strip().rstrip("/")
            if cleaned and cleaned not in origins:
                origins.append(cleaned)
        if self.app_env.lower() in {"development", "test"}:
            for dev_origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
                if dev_origin not in origins:
                    origins.append(dev_origin)
        return origins

    @property
    def is_ai_configured(self) -> bool:
        return bool(self.ai_api_key.strip() and self.ai_provider.strip())

    @property
    def has_service_role(self) -> bool:
        return bool(self.supabase_secret_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
