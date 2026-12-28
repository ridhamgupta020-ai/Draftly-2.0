"""Integration tests for FastAPI routes, RBAC, isolation, AI, subscriptions, and SEO."""


def test_health_and_readiness_endpoints(app_and_client):
    _, client, _ = app_and_client
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["payments_enabled"] is False
    assert data["ai_enabled"] is False
    assert "X-Content-Type-Options" in r.headers
    assert r.headers["X-Frame-Options"] == "DENY"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["supabase_reachable"] is True


def test_public_articles_exclude_drafts_and_gate_premium(app_and_client, make_jwt):
    _, client, _ = app_and_client
    # Public listing only returns published stories
    resp = client.get("/api/v1/articles")
    assert resp.status_code == 200
    slugs = [a["slug"] for a in resp.json()["items"]]
    assert "public-story" in slugs
    assert "secret-draft" not in slugs

    # Draft cannot be read anonymously
    draft_resp = client.get("/api/v1/articles/secret-draft")
    assert draft_resp.status_code == 404

    # Draft cannot be read by another user
    bob_token = make_jwt(sub="22222222-2222-2222-2222-222222222222", email="bob@example.com")
    bob_draft = client.get("/api/v1/articles/secret-draft", headers={"Authorization": f"Bearer {bob_token}"})
    assert bob_draft.status_code == 404

    # Premium story is paywalled for unentitled reader
    prem_resp = client.get("/api/v1/articles/premium-deep-dive", headers={"Authorization": f"Bearer {bob_token}"})
    assert prem_resp.status_code == 200
    assert prem_resp.json()["paywalled"] is True
    assert "Full secret premium analysis" not in prem_resp.json()["article"]["content_markdown"]


def test_author_crud_autosave_conflict_and_cross_user_isolation(app_and_client, make_jwt):
    _, client, _ = app_and_client
    alice_token = make_jwt(sub="11111111-1111-1111-1111-111111111111")
    bob_token = make_jwt(sub="22222222-2222-2222-2222-222222222222")

    # Create article as Alice
    created = client.post(
        "/api/v1/articles",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={
            "title": "My New Story",
            "content_markdown": "Body text",
            "content_html": "<p>Body</p><script>alert(1)</script>",
            "tags": ["engineering"],
        },
    )
    assert created.status_code == 201
    art = created.json()["article"]
    assert "<script>" not in art["content_html"]

    # Bob cannot update Alice's article
    forbidden = client.patch(
        f"/api/v1/articles/{art['id']}",
        headers={"Authorization": f"Bearer {bob_token}"},
        json={"title": "Hijacked"},
    )
    assert forbidden.status_code == 403

    # Stale autosave timestamp returns 409 conflict
    conflict = client.patch(
        f"/api/v1/articles/{art['id']}",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"title": "Stale Edit", "expected_updated_at": "2020-01-01T00:00:00Z"},
    )
    assert conflict.status_code == 409


def test_admin_rbac_requires_server_verified_role(app_and_client, make_jwt):
    _, client, _ = app_and_client
    reader_token = make_jwt(sub="22222222-2222-2222-2222-222222222222")
    admin_token = make_jwt(sub="33333333-3333-3333-3333-333333333333")

    unauth = client.get("/api/v1/admin/overview")
    assert unauth.status_code == 401

    forbidden = client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {reader_token}"})
    assert forbidden.status_code == 403

    allowed = client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {admin_token}"})
    assert allowed.status_code == 200
    assert allowed.json()["users"]["total"] == 3


def test_ai_assistant_gracefully_disabled_when_unconfigured(app_and_client, make_jwt):
    _, client, _ = app_and_client
    alice_token = make_jwt(sub="11111111-1111-1111-1111-111111111111")

    status_resp = client.get("/api/v1/ai/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["enabled"] is False

    assist = client.post(
        "/api/v1/ai/assist",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"action_type": "titles", "text": "Building resilient APIs"},
    )
    assert assist.status_code == 503
    assert assist.json()["error"]["code"] == "ai_not_configured"


def test_subscriptions_disabled_and_no_razorpay(app_and_client, make_jwt):
    _, client, _ = app_and_client
    bob_token = make_jwt(sub="22222222-2222-2222-2222-222222222222")

    plans = client.get("/api/v1/subscriptions/plans")
    assert plans.status_code == 200
    assert plans.json()["payments_enabled"] is False

    checkout = client.post(
        "/api/v1/subscriptions/checkout",
        headers={"Authorization": f"Bearer {bob_token}"},
        json={"plan_code": "draftly_plus_monthly"},
    )
    assert checkout.status_code == 503
    assert checkout.json()["error"]["code"] == "payments_unavailable"


def test_seo_sitemap_and_robots_exclude_drafts(app_and_client):
    _, client, _ = app_and_client
    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    assert "public-story" in sitemap.text
    assert "secret-draft" not in sitemap.text

    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    assert "Disallow: /admin" in robots.text

    seo_page = client.get("/seo/articles/public-story")
    assert seo_page.status_code == 200
    assert 'property="og:title"' in seo_page.text
    assert "application/ld+json" in seo_page.text


def test_health_and_readiness_work_without_optional_credentials(app_and_client):
    _, client, _ = app_and_client

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["ai_enabled"] is False
    assert health.json()["payments_enabled"] is False

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.json()["service_role_configured"] is False


def test_community_comments_likes_bookmarks_follows_and_analytics(app_and_client, make_jwt):
    _, client, _ = app_and_client
    alice_token = make_jwt(sub="11111111-1111-1111-1111-111111111111")
    bob_token = make_jwt(sub="22222222-2222-2222-2222-222222222222")
    article_id = "44444444-4444-4444-4444-444444444444"

    # Bob likes, bookmarks, and comments on Alice's public story
    assert client.post(f"/api/v1/likes/articles/{article_id}", headers={"Authorization": f"Bearer {bob_token}"}).status_code == 200
    assert client.post("/api/v1/bookmarks", headers={"Authorization": f"Bearer {bob_token}"}, json={"article_id": article_id, "note": "Great read"}).status_code == 200

    c_resp = client.post(
        "/api/v1/comments",
        headers={"Authorization": f"Bearer {bob_token}"},
        json={"article_id": article_id, "body": "<b>Insightful</b> post!"},
    )
    assert c_resp.status_code == 201
    comment_id = c_resp.json()["comment"]["id"]

    # Alice cannot edit Bob's comment
    assert client.patch(
        f"/api/v1/comments/{comment_id}",
        headers={"Authorization": f"Bearer {alice_token}"},
        json={"body": "Tampered"},
    ).status_code == 403

    # Bob follows Alice, cannot follow himself
    assert client.post("/api/v1/follows/11111111-1111-1111-1111-111111111111", headers={"Authorization": f"Bearer {bob_token}"}).status_code == 200
    assert client.post("/api/v1/follows/22222222-2222-2222-2222-222222222222", headers={"Authorization": f"Bearer {bob_token}"}).status_code == 400

    # Creator analytics separates measured and estimated metrics
    analytics = client.get("/api/v1/analytics/creator?period=monthly", headers={"Authorization": f"Bearer {alice_token}"})
    assert analytics.status_code == 200
    payload = analytics.json()
    assert payload["measured"]["published_articles"] >= 1
    assert "unique_readers_in_period" in payload["estimates"]

