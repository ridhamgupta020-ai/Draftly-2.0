"""Tests for ES256 JWKS verification, HTML XSS sanitization, and rate limiting."""

import asyncio

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException

from app.core.config import Settings
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.sanitize import compute_reading_metrics, sanitize_html, slugify
from app.core.security import SupabaseJWTVerifier
from tests.conftest import FakeJWKClient


def test_cors_configuration_allows_the_configured_vercel_frontend():
    origin = "https://frontend-seven-gamma-44.vercel.app"
    settings = Settings(
        FRONTEND_URL=origin,
        CORS_ALLOWED_ORIGINS=f"{origin},https://draftly-2-0.vercel.app",
    )

    assert settings.cors_origins_list[:2] == [origin, "https://draftly-2-0.vercel.app"]
    assert "http://localhost:5173" in settings.cors_origins_list


def test_jwt_verifier_accepts_valid_es256_token(test_settings, ec_keypair, make_jwt):
    _, public_key = ec_keypair
    verifier = SupabaseJWTVerifier(test_settings, jwk_client=FakeJWKClient(public_key))
    token = make_jwt(sub="11111111-1111-1111-1111-111111111111", email="alice@example.com")
    verified = verifier.verify(token)
    assert verified.sub == "11111111-1111-1111-1111-111111111111"
    assert verified.email == "alice@example.com"


def test_jwt_verifier_rejects_expired_token(test_settings, ec_keypair, make_jwt):
    _, public_key = ec_keypair
    verifier = SupabaseJWTVerifier(test_settings, jwk_client=FakeJWKClient(public_key))
    token = make_jwt(exp_delta_minutes=-5)
    with pytest.raises(HTTPException) as exc:
        verifier.verify(token)
    assert exc.value.status_code == 401


def test_jwt_verifier_rejects_wrong_issuer_and_audience(test_settings, ec_keypair, make_jwt):
    _, public_key = ec_keypair
    verifier = SupabaseJWTVerifier(test_settings, jwk_client=FakeJWKClient(public_key))

    with pytest.raises(HTTPException):
        verifier.verify(make_jwt(iss="https://evil.example.com/auth/v1"))
    with pytest.raises(HTTPException):
        verifier.verify(make_jwt(aud="anon"))


def test_jwt_verifier_rejects_forged_signature(test_settings, ec_keypair, make_jwt):
    _, public_key = ec_keypair
    other_private = ec.generate_private_key(ec.SECP256R1())
    forged = jwt.encode(
        {
            "sub": "33333333-3333-3333-3333-333333333333",
            "aud": "authenticated",
            "iss": test_settings.jwt_issuer,
            "exp": 9999999999,
        },
        other_private,
        algorithm="ES256",
    )
    verifier = SupabaseJWTVerifier(test_settings, jwk_client=FakeJWKClient(public_key))
    with pytest.raises(HTTPException) as exc:
        verifier.verify(forged)
    assert exc.value.status_code == 401


def test_sanitize_html_strips_xss_vectors():
    dirty = (
        '<h2>Title</h2><script>alert(1)</script>'
        '<p onclick="steal()">Safe <a href="javascript:alert(2)" target="_blank">bad</a> '
        '<a href="https://draftly.app/story" target="_blank">good</a></p>'
        '<img src="https://cdn.example.com/pic.png" onerror="alert(3)" alt="ok">'
        '<iframe src="https://evil.com"></iframe>'
    )
    cleaned = sanitize_html(dirty)
    assert "<script" not in cleaned
    assert "alert(" not in cleaned
    assert "onclick" not in cleaned
    assert "onerror" not in cleaned
    assert "javascript:" not in cleaned
    assert "<iframe" not in cleaned
    assert 'href="https://draftly.app/story"' in cleaned
    assert 'rel="noopener noreferrer nofollow"' in cleaned


def test_reading_metrics_and_slugify():
    words, mins = compute_reading_metrics("word " * 450)
    assert words == 450
    assert mins == 2
    assert slugify("Hello, Draftly 2.0!") == "hello-draftly-2-0"


def test_sliding_window_rate_limiter():
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)

    async def _run():
        ok1, _ = await limiter.check("user-1")
        ok2, _ = await limiter.check("user-1")
        ok3, retry = await limiter.check("user-1")
        assert ok1 is True
        assert ok2 is True
        assert ok3 is False
        assert retry >= 1

    asyncio.run(_run())
