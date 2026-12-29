"""Disposable PostgreSQL integration tests for the RLS reconciliation migration."""

import os
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict
from psycopg import sql


ROOT = Path(__file__).resolve().parents[2]
BOOTSTRAP = ROOT / "scripts/tests/supabase_test_bootstrap.sql"
INITIAL = Path(
    os.environ.get(
        "DRAFTLY_INITIAL_MIGRATION_PATH",
        ROOT / "supabase/migrations/20261228083135_initial_draftly_schema.sql",
    )
)
STORAGE = Path(
    os.environ.get(
        "DRAFTLY_STORAGE_MIGRATION_PATH",
        ROOT / "supabase/migrations/20261228083136_storage_and_realtime.sql",
    )
)
CORRECTION = ROOT / "supabase/migrations/20261228162000_premium_article_rls.sql"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _as_role(dsn: str, role: str, user_id: uuid.UUID | None, query: str, params=()):
    with psycopg.connect(dsn) as conn:
        with conn.transaction():
            conn.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(role)))
            conn.execute(
                "SELECT set_config('request.jwt.claim.sub', %s, true)",
                (str(user_id) if user_id else "",),
            )
            return conn.execute(query, params).fetchall()


@pytest.fixture(scope="session")
def migrated_database():
    dsn = os.environ.get("DRAFTLY_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("DRAFTLY_TEST_DATABASE_URL must point to a disposable PostgreSQL database")
    host = conninfo_to_dict(dsn).get("host", "")
    if host and any(item.strip() not in {"localhost", "127.0.0.1", "::1"} for item in host.split(",")):
        raise RuntimeError("RLS migration tests only run against loopback PostgreSQL databases")

    ids = {name: uuid.uuid4() for name in ("author", "member", "outsider", "admin", "moderator")}
    ids.update({name: uuid.uuid4() for name in ("free", "premium", "author_draft", "other_draft")})
    try:
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute(_read(BOOTSTRAP), prepare=False)
            conn.execute(_read(INITIAL), prepare=False)
            extensions = {
                row[0]
                for row in conn.execute(
                    "SELECT extname FROM pg_extension WHERE extname IN ('pgcrypto', 'pg_trgm')"
                ).fetchall()
            }
            assert extensions == {"pgcrypto", "pg_trgm"}
            required_functions = (
                "public.is_admin_or_mod(uuid)",
                "public.has_active_entitlement(uuid,text)",
                "public.has_role(uuid,public.app_role)",
                "public.set_updated_at()",
            )
            function_rows = conn.execute(
                "SELECT name, to_regprocedure(name) IS NOT NULL "
                "FROM unnest(%s::text[]) AS required(name)",
                (list(required_functions),),
            ).fetchall()
            missing_functions = [name for name, exists in function_rows if not exists]
            assert not missing_functions, (
                "Initial migration did not commit its required functions: "
                + ", ".join(missing_functions)
            )
            conn.execute(_read(STORAGE), prepare=False)

            # Re-run both migrations against the existing schema to catch duplicate
            # policy/object errors before testing the corrective migration.
            conn.execute(_read(INITIAL), prepare=False)
            conn.execute(_read(STORAGE), prepare=False)
            policy_counts = dict(
                conn.execute(
                    "SELECT schemaname, count(*) FROM pg_policies "
                    "WHERE schemaname IN ('public', 'storage') GROUP BY schemaname"
                ).fetchall()
            )
            assert policy_counts == {"public": 60, "storage": 8}
            conn.execute(
                "GRANT SELECT ON public.articles, public.subscriptions TO anon, authenticated; "
                "GRANT SELECT ON storage.objects TO authenticated;"
            )

            for name in ("author", "member", "outsider", "admin", "moderator"):
                conn.execute(
                    "INSERT INTO auth.users (id, email) VALUES (%s, %s)",
                    (ids[name], f"{name}-{ids[name].hex[:8]}@example.test"),
                )
            conn.execute(
                "INSERT INTO public.user_roles (user_id, role) VALUES (%s, 'admin'), (%s, 'moderator')",
                (ids["admin"], ids["moderator"]),
            )
            article_rows = [
                (ids["free"], ids["author"], "rls-test-free", "published", False),
                (ids["premium"], ids["author"], "rls-test-premium", "published", True),
                (ids["author_draft"], ids["author"], "rls-test-author-draft", "draft", True),
                (ids["other_draft"], ids["outsider"], "rls-test-other-draft", "draft", False),
            ]
            for article_id, author_id, slug, status, premium in article_rows:
                conn.execute(
                    "INSERT INTO public.articles (id, author_id, slug, title, status, is_premium) "
                    "VALUES (%s, %s, %s, %s, %s::public.article_status, %s)",
                    (article_id, author_id, slug, slug, status, premium),
                )
            conn.execute(
                "INSERT INTO public.subscription_entitlements (user_id, entitlement_key, is_active) "
                "VALUES (%s, 'premium_articles', true)",
                (ids["member"],),
            )
            plan = uuid.uuid4()
            ids["plan"] = plan
            conn.execute(
                "INSERT INTO public.subscription_plans (id, code, name) VALUES (%s, %s, 'RLS test plan')",
                (plan, f"rls_test_{uuid.uuid4().hex[:8]}"),
            )
            for user in ("author", "outsider"):
                conn.execute(
                    "INSERT INTO public.subscriptions (user_id, plan_id) VALUES (%s, %s)",
                    (ids[user], plan),
                )
            for user in ("author", "outsider"):
                conn.execute(
                    "INSERT INTO storage.objects (id, bucket_id, name) VALUES (%s, 'private-draft-media', %s)",
                    (uuid.uuid4(), f"{ids[user]}/draft.png"),
                )

            # Establish that the original published-article policy exposed premium rows.
            baseline = _as_role(
                dsn,
                "anon",
                None,
                "SELECT slug FROM public.articles WHERE id = %s",
                (ids["premium"],),
            )
            assert baseline == [("rls-test-premium",)]

            # Run the correction twice to prove safe migration reruns on an existing schema.
            conn.execute(_read(CORRECTION), prepare=False)
            conn.execute(_read(CORRECTION), prepare=False)
    except Exception:
        raise

    yield dsn, ids

    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(
            "DELETE FROM auth.users WHERE id = ANY(%s)",
            ([ids[k] for k in ("author", "member", "outsider", "admin", "moderator")],),
        )
        conn.execute(
            "DELETE FROM storage.objects WHERE name = ANY(%s)",
            ([f"{ids[k]}/draft.png" for k in ("author", "outsider")],),
        )
        conn.execute("DELETE FROM public.subscription_plans WHERE id = %s", (ids["plan"],))


def test_corrected_article_policy_is_unique_and_entitlement_gated(migrated_database):
    dsn, _ = migrated_database
    with psycopg.connect(dsn) as conn:
        rows = conn.execute(
            "SELECT cmd, qual FROM pg_policies "
            "WHERE schemaname='public' AND tablename='articles' "
            "AND policyname='articles_public_or_owner_read'"
        ).fetchall()
        rls_enabled = conn.execute(
            "SELECT relrowsecurity FROM pg_class WHERE oid='public.articles'::regclass"
        ).fetchone()[0]

    assert len(rows) == 1
    assert rows[0][0] == "SELECT"
    assert "has_active_entitlement" in rows[0][1]
    assert "is_premium" in rows[0][1]
    assert rls_enabled is True


def test_article_access_keeps_public_free_owner_and_admin_rules(migrated_database):
    dsn, ids = migrated_database
    query = "SELECT slug FROM public.articles ORDER BY slug"

    anon = {row[0] for row in _as_role(dsn, "anon", None, query)}
    outsider = {row[0] for row in _as_role(dsn, "authenticated", ids["outsider"], query)}
    entitled = {row[0] for row in _as_role(dsn, "authenticated", ids["member"], query)}
    author = {row[0] for row in _as_role(dsn, "authenticated", ids["author"], query)}
    admin = {row[0] for row in _as_role(dsn, "authenticated", ids["admin"], query)}
    moderator = {row[0] for row in _as_role(dsn, "authenticated", ids["moderator"], query)}

    assert anon == {"rls-test-free"}
    assert outsider == {"rls-test-free", "rls-test-other-draft"}
    assert entitled == {"rls-test-free", "rls-test-premium"}
    assert author == {"rls-test-free", "rls-test-premium", "rls-test-author-draft"}
    assert admin == {"rls-test-free", "rls-test-premium", "rls-test-author-draft", "rls-test-other-draft"}
    assert moderator == admin


def test_subscription_and_private_storage_access_remain_cross_user_scoped(migrated_database):
    dsn, ids = migrated_database
    subscriptions_query = "SELECT user_id FROM public.subscriptions ORDER BY user_id"
    own_subscriptions = _as_role(dsn, "authenticated", ids["author"], subscriptions_query)
    other_subscriptions = _as_role(dsn, "authenticated", ids["member"], subscriptions_query)
    admin_subscriptions = _as_role(dsn, "authenticated", ids["admin"], subscriptions_query)

    storage_query = (
        "SELECT name FROM storage.objects WHERE bucket_id='private-draft-media' ORDER BY name"
    )
    own_objects = _as_role(dsn, "authenticated", ids["author"], storage_query)
    other_objects = _as_role(dsn, "authenticated", ids["member"], storage_query)
    admin_objects = _as_role(dsn, "authenticated", ids["admin"], storage_query)

    assert own_subscriptions == [(ids["author"],)]
    assert other_subscriptions == []
    assert len(admin_subscriptions) == 2
    assert own_objects == [(f"{ids['author']}/draft.png",)]
    assert other_objects == []
    assert len(admin_objects) == 2
