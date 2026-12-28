# Draftly 2.0 — Project Status

**Branch**: `feature/draftly-2-0-fresh-build`  
**Supabase Project**: `jzkrcbgihfisoscucjqz` (`Draftly-2.0`)  

## Completed Modules
- **Phase 1 — Foundation**: Monorepo structure, `.gitignore`, `.env.example`, `render.yaml`, `frontend/vercel.json`, `.github/workflows/ci.yml`.
- **Phase 2 — Database & Storage**: 32-table normalized PostgreSQL schema, triggers, transactional RPCs, RLS policies on 100% of tables, 8 storage buckets with owner-scoped RLS, Realtime notifications publication.
- **Phase 3 — FastAPI Backend**: ES256 JWKS JWT verification, DB-backed RBAC, 15 `/api/v1` route groups, `/health`, `/ready`, `/docs`, `/sitemap.xml`, `/robots.txt`, `/seo/articles/{slug}`, HTML XSS sanitizer, sliding-window rate limiter, 15 passing Pytest tests, Ruff clean.
- **Phase 4–6 — Frontend & Features**: Complete `#141414` / `#E5FF53` / `#AC91F6` / `#FFFFFF` design system, light/dark themes, all 45 required application pages, rich-text editor with autosave/conflict protection, Video Creator Studio, AI assistant UI, Publications, Analytics, Subscriptions (no Razorpay, payments disabled), and Admin Console.
- **Phase 7 — Edge Functions**: `scheduled-publisher`, `notification-dispatcher`, `media-cleanup`, `analytics-aggregator`.

## Pending Hosted Approvals (Not Yet Applied)
1. Linking & pushing SQL migrations (`supabase db push --remote --dry-run` -> `supabase db push --remote`).
2. Configuring Google OAuth provider redirect URLs in hosted Supabase Auth.
3. Deploying Supabase Edge Functions (`scheduled-publisher`, etc.).
4. Setting private secrets (`SUPABASE_SECRET_KEY`, `DATABASE_URL`, `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`) on Render and Vercel.
5. Triggering initial Render & Vercel deployments.
