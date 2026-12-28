# API Reference — Draftly 2.0

Base URL: `https://draftly-2-0.onrender.com`  
Interactive OpenAPI docs: `/docs` and `/redoc`

## Infrastructure & SEO
- `GET /health` — Service health and feature flags (`ai_enabled`, `payments_enabled`)
- `GET /ready` — Supabase reachability probe
- `GET /sitemap.xml` — Published article sitemap (excludes drafts/scheduled/private content)
- `GET /robots.txt` — Crawler rules
- `GET /seo/articles/{slug}` — Prerendered Open Graph, Twitter Card, Canonical & JSON-LD metadata

## `/api/v1` Endpoint Groups
- `/api/v1/auth` — `/me`, `/session`, `/onboarding`, `/settings`, `/account`
- `/api/v1/profiles` — `/me`, `/{username}`, `/{username}/articles`, `/blocks`
- `/api/v1/articles` — CRUD, autosave (`expected_updated_at`), `/publish`, `/schedule`, `/unpublish`, `/archive`, `/versions`, `/view`, `/reading-history`
- `/api/v1/comments`, `/api/v1/likes`, `/api/v1/bookmarks`, `/api/v1/follows`, `/api/v1/reports`
- `/api/v1/search` — Full-text search, `/trending`, `/feed`, `/categories`, `/tags`
- `/api/v1/notifications` — List, `/read-all`, `/{id}/read`
- `/api/v1/analytics` — `/creator?period=daily|weekly|monthly|yearly`
- `/api/v1/publications` — CRUD, `/invite`, `/submit`, `/submissions/{id}/review`, `/follow`
- `/api/v1/subscriptions` — `/plans`, `/me`, `/checkout` (`503` while `PAYMENTS_ENABLED=false`)
- `/api/v1/videos` — CRUD, `/upload-url`, `/publish`, `/unpublish`, `/like`, `/comments`
- `/api/v1/ai` — `/status`, `/assist`
- `/api/v1/admin` — `/overview`, `/users`, `/users/{id}/roles`, `/users/{id}/suspend`, `/reports`, `/moderation/actions`, `/audit-logs`
