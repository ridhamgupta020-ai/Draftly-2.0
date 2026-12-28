"""Authentication and RBAC authorization dependencies."""

from dataclasses import dataclass, field
from typing import Callable, Optional, Set

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.security import SupabaseJWTVerifier, VerifiedToken
from app.services.supabase_client import SupabaseClient

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    """Verified authenticated user context resolved from JWT + server-side DB roles."""

    user_id: str
    email: Optional[str]
    raw_token: str
    roles: Set[str] = field(default_factory=lambda: {"reader"})
    is_suspended: bool = False

    def has_any_role(self, required: Set[str]) -> bool:
        return bool(self.roles.intersection(required))


def get_supabase_client(request: Request) -> SupabaseClient:
    return request.app.state.supabase_client


def get_jwt_verifier(request: Request) -> SupabaseJWTVerifier:
    return request.app.state.jwt_verifier


async def _load_server_roles_and_status(
    supabase: SupabaseClient,
    token: VerifiedToken,
) -> tuple[Set[str], bool]:
    """Fetch authoritative user roles from DB; never trust frontend headers or claims."""
    roles: Set[str] = {"reader"}
    is_suspended = False
    try:
        rows = await supabase.select(
            "user_roles",
            columns="role",
            filters={"user_id": f"eq.{token.sub}"},
            user_jwt=token.raw_token,
        )
        if isinstance(rows, list):
            for r in rows:
                role_val = r.get("role")
                if isinstance(role_val, str):
                    roles.add(role_val)
        profile = await supabase.select(
            "profiles",
            columns="is_suspended",
            filters={"id": f"eq.{token.sub}"},
            user_jwt=token.raw_token,
            single=True,
        )
        if isinstance(profile, dict):
            is_suspended = bool(profile.get("is_suspended", False))
    except HTTPException as exc:
        if exc.status_code in {401, 403}:
            raise
        # If profile/roles cannot be queried transiently, keep minimal 'reader' least privilege
    return roles, is_suspended


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    verifier: SupabaseJWTVerifier = Depends(get_jwt_verifier),
    supabase: SupabaseClient = Depends(get_supabase_client),
) -> Optional[AuthContext]:
    if not credentials or not credentials.credentials:
        return None
    verified = verifier.verify(credentials.credentials)
    roles, is_suspended = await _load_server_roles_and_status(supabase, verified)
    return AuthContext(
        user_id=verified.sub,
        email=verified.email,
        raw_token=verified.raw_token,
        roles=roles,
        is_suspended=is_suspended,
    )


async def get_current_user(
    user: Optional[AuthContext] = Depends(get_optional_user),
) -> AuthContext:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "authentication_required", "message": "Authentication required."},
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "account_suspended", "message": "Your account is currently suspended."},
        )
    return user


def require_roles(*allowed_roles: str) -> Callable:
    required = set(allowed_roles)

    async def _dependency(user: AuthContext = Depends(get_current_user)) -> AuthContext:
        if not user.has_any_role(required):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "insufficient_permissions",
                    "message": "You do not have permission to perform this action.",
                },
            )
        return user

    return _dependency


def get_app_settings() -> Settings:
    return get_settings()
