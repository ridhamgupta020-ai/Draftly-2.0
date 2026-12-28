"""Pytest fixtures with real ES256 keypair JWT signing and stateful fake Supabase backend."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import SupabaseJWTVerifier
from app.main import create_app


class _FakeSigningKey:
    def __init__(self, key: Any) -> None:
        self.key = key


class FakeJWKClient:
    def __init__(self, public_key: Any) -> None:
        self.public_key = public_key

    def get_signing_key_from_jwt(self, token: str) -> _FakeSigningKey:
        return _FakeSigningKey(self.public_key)


class FakeSupabaseClient:
    """In-memory relational mock of Supabase PostgREST + RPC + Storage for isolated API tests."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.http = None
        now = datetime.now(timezone.utc).isoformat()
        self.tables: Dict[str, List[Dict[str, Any]]] = {
            "profiles": [
                {
                    "id": "11111111-1111-1111-1111-111111111111",
                    "username": "alice_writer",
                    "display_name": "Alice Writer",
                    "bio": "Tech essayist",
                    "is_suspended": False,
                    "followers_count": 12,
                    "following_count": 3,
                    "created_at": now,
                },
                {
                    "id": "22222222-2222-2222-2222-222222222222",
                    "username": "bob_reader",
                    "display_name": "Bob Reader",
                    "bio": "Reader",
                    "is_suspended": False,
                    "followers_count": 1,
                    "following_count": 5,
                    "created_at": now,
                },
                {
                    "id": "33333333-3333-3333-3333-333333333333",
                    "username": "admin_user",
                    "display_name": "Draftly Admin",
                    "bio": "Platform Admin",
                    "is_suspended": False,
                    "followers_count": 0,
                    "following_count": 0,
                    "created_at": now,
                },
            ],
            "user_roles": [
                {"id": str(uuid4()), "user_id": "11111111-1111-1111-1111-111111111111", "role": "author"},
                {"id": str(uuid4()), "user_id": "22222222-2222-2222-2222-222222222222", "role": "reader"},
                {"id": str(uuid4()), "user_id": "33333333-3333-3333-3333-333333333333", "role": "admin"},
            ],
            "user_settings": [
                {"id": str(uuid4()), "user_id": "11111111-1111-1111-1111-111111111111", "theme_preference": "dark"}
            ],
            "categories": [
                {"id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "slug": "engineering", "name": "Engineering", "accent_color": "#AC91F6"}
            ],
            "tags": [],
            "article_tags": [],
            "articles": [
                {
                    "id": "44444444-4444-4444-4444-444444444444",
                    "author_id": "11111111-1111-1111-1111-111111111111",
                    "slug": "public-story",
                    "title": "Public Story",
                    "subtitle": "Open editorial",
                    "excerpt": "Open excerpt",
                    "content_markdown": "Hello world",
                    "content_html": "<p>Hello world</p>",
                    "status": "published",
                    "is_premium": False,
                    "word_count": 2,
                    "reading_time_minutes": 1,
                    "views_count": 10,
                    "likes_count": 2,
                    "comments_count": 0,
                    "bookmarks_count": 0,
                    "published_at": now,
                    "updated_at": now,
                },
                {
                    "id": "55555555-5555-5555-5555-555555555555",
                    "author_id": "11111111-1111-1111-1111-111111111111",
                    "slug": "secret-draft",
                    "title": "Secret Draft",
                    "subtitle": "Not ready",
                    "excerpt": "Draft excerpt",
                    "content_markdown": "Private draft body",
                    "content_html": "<p>Private draft body</p>",
                    "status": "draft",
                    "is_premium": False,
                    "word_count": 3,
                    "reading_time_minutes": 1,
                    "views_count": 0,
                    "likes_count": 0,
                    "comments_count": 0,
                    "bookmarks_count": 0,
                    "published_at": None,
                    "updated_at": now,
                },
                {
                    "id": "66666666-6666-6666-6666-666666666666",
                    "author_id": "11111111-1111-1111-1111-111111111111",
                    "slug": "premium-deep-dive",
                    "title": "Premium Deep Dive",
                    "subtitle": "Subscribers only",
                    "excerpt": "Teaser preview only",
                    "content_markdown": "Full secret premium analysis",
                    "content_html": "<p>Full secret premium analysis</p>",
                    "status": "published",
                    "is_premium": True,
                    "word_count": 4,
                    "reading_time_minutes": 1,
                    "views_count": 5,
                    "likes_count": 1,
                    "comments_count": 0,
                    "bookmarks_count": 0,
                    "published_at": now,
                    "updated_at": now,
                },
            ],
            "article_versions": [],
            "comments": [],
            "likes": [],
            "bookmarks": [],
            "follows": [],
            "blocked_users": [],
            "article_views": [],
            "reading_history": [],
            "publications": [],
            "publication_members": [],
            "publication_articles": [],
            "publication_followers": [],
            "subscription_plans": [
                {"id": str(uuid4()), "code": "free", "name": "Reader Free", "price_cents": 0, "currency": "USD", "billing_interval": "free", "features": [], "is_active": True},
                {"id": str(uuid4()), "code": "draftly_plus_monthly", "name": "Draftly Plus", "price_cents": 900, "currency": "USD", "billing_interval": "month", "features": [], "is_active": True},
            ],
            "subscriptions": [],
            "subscription_entitlements": [],
            "videos": [],
            "video_assets": [],
            "video_comments": [],
            "video_likes": [],
            "notifications": [],
            "ai_usage": [],
            "content_reports": [],
            "moderation_actions": [],
            "audit_logs": [],
        }

    def _matches(self, row: Dict[str, Any], filters: Optional[Dict[str, str]]) -> bool:
        if not filters:
            return True
        for k, expr in filters.items():
            if k in {"or", "search_vector"}:
                continue
            val = row.get(k)
            if expr.startswith("eq."):
                target = expr[3:]
                if target == "true":
                    if val is not True:
                        return False
                elif target == "false":
                    if val is not False:
                        return False
                elif str(val) != target:
                    return False
            elif expr.startswith("neq."):
                if str(val) == expr[4:]:
                    return False
            elif expr.startswith("in.(") and expr.endswith(")"):
                items = [x.strip() for x in expr[4:-1].split(",") if x.strip()]
                if str(val) not in items:
                    return False
        return True

    async def select(self, table: str, *, columns: str = "*", filters=None, order=None, limit=None, offset=None, user_jwt=None, use_service_role=False, single=False):
        rows = [dict(r) for r in self.tables.get(table, []) if self._matches(r, filters)]
        if offset:
            rows = rows[offset:]
        if limit is not None:
            rows = rows[:limit]
        if single:
            return rows[0] if rows else None
        return rows

    async def insert(self, table: str, payload, *, user_jwt=None, use_service_role=False, upsert=False, on_conflict=None):
        items = payload if isinstance(payload, list) else [payload]
        inserted = []
        now = datetime.now(timezone.utc).isoformat()
        for item in items:
            rec = dict(item)
            rec.setdefault("id", str(uuid4()))
            rec.setdefault("created_at", now)
            rec.setdefault("updated_at", now)
            self.tables.setdefault(table, []).append(rec)
            inserted.append(rec)
        return inserted

    async def update(self, table: str, filters, payload, *, user_jwt=None, use_service_role=False):
        updated = []
        now = datetime.now(timezone.utc).isoformat()
        for row in self.tables.get(table, []):
            if self._matches(row, filters):
                row.update(payload)
                row["updated_at"] = now
                updated.append(dict(row))
        return updated

    async def delete(self, table: str, filters, *, user_jwt=None, use_service_role=False):
        kept = []
        removed = []
        for row in self.tables.get(table, []):
            if self._matches(row, filters):
                removed.append(row)
            else:
                kept.append(row)
        self.tables[table] = kept
        return removed

    async def rpc(self, fn_name: str, payload=None, *, user_jwt=None, use_service_role=False):
        return True

    async def health_ping(self) -> bool:
        return True


@pytest.fixture()
def ec_keypair():
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    return private_key, public_key


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        APP_NAME="Draftly 2.0 Test",
        APP_ENV="test",
        SUPABASE_URL="https://jzkrcbgihfisoscucjqz.supabase.co",
        SUPABASE_PUBLISHABLE_KEY="sb_publishable_test_key",
        SUPABASE_JWKS_URL="https://jzkrcbgihfisoscucjqz.supabase.co/auth/v1/.well-known/jwks.json",
        SUPABASE_SECRET_KEY="",
        AI_PROVIDER="",
        AI_API_KEY="",
        PAYMENTS_ENABLED=False,
    )


@pytest.fixture()
def make_jwt(ec_keypair, test_settings):
    private_key, _ = ec_keypair

    def _mint(
        sub: str = "11111111-1111-1111-1111-111111111111",
        email: str = "alice@example.com",
        exp_delta_minutes: int = 30,
        aud: str = "authenticated",
        iss: Optional[str] = None,
    ) -> str:
        now = datetime.now(timezone.utc)
        payload = {
            "sub": sub,
            "email": email,
            "aud": aud,
            "iss": iss or test_settings.jwt_issuer,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=exp_delta_minutes)).timestamp()),
            "role": "authenticated",
        }
        return jwt.encode(payload, private_key, algorithm="ES256", headers={"kid": "test-kid"})

    return _mint


@pytest.fixture()
def app_and_client(test_settings, ec_keypair):
    _, public_key = ec_keypair
    app = create_app(test_settings)
    fake_db = FakeSupabaseClient(test_settings)
    app.state.supabase_client = fake_db
    app.state.jwt_verifier = SupabaseJWTVerifier(
        test_settings,
        jwk_client=FakeJWKClient(public_key),
    )
    client = TestClient(app)
    return app, client, fake_db
