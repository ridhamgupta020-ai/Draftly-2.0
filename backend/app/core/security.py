"""JWT signature and claim verification against Supabase JWKS."""

from dataclasses import dataclass
from typing import Any, Dict, Optional

import jwt
from fastapi import HTTPException, status
from jwt import PyJWKClient

from app.core.config import Settings


@dataclass(frozen=True)
class VerifiedToken:
    """Verified Supabase Auth JWT payload."""

    sub: str
    email: Optional[str]
    role_claim: Optional[str]
    aal: Optional[str]
    raw_claims: Dict[str, Any]
    raw_token: str


class SupabaseJWTVerifier:
    """Verifies Supabase JWTs using the project's JWKS endpoint."""

    def __init__(self, settings: Settings, jwk_client: Optional[PyJWKClient] = None) -> None:
        self.settings = settings
        self._jwk_client = jwk_client or PyJWKClient(
            settings.supabase_jwks_url,
            cache_keys=True,
            lifespan=3600,
        )

    def verify(self, token: str) -> VerifiedToken:
        if not token or len(token) > 8192:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            signing_key = self._jwk_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["ES256", "RS256", "EdDSA"],
                audience=self.settings.jwt_audience,
                issuer=self.settings.jwt_issuer,
                options={
                    "require": ["exp", "sub", "iss", "aud"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iss": True,
                    "verify_aud": True,
                },
                leeway=15,
            )
        except jwt.ExpiredSignatureError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session token has expired.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc
        except jwt.PyJWTError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token signature or claims verification failed.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

        sub = claims.get("sub")
        if not isinstance(sub, str) or not sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token subject is missing.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return VerifiedToken(
            sub=sub,
            email=claims.get("email"),
            role_claim=claims.get("role"),
            aal=claims.get("aal"),
            raw_claims=claims,
            raw_token=token,
        )
