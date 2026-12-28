# Security Policy — Draftly 2.0

## Implemented Controls
1. **Authentication**: Exclusively Supabase Auth with PKCE OAuth flow and ES256 JWKS verification in FastAPI (`iss`, `aud`, `exp`, `sub` verified).
2. **Authorization**: Server-verified roles queried from `public.user_roles`. Frontend role claims or headers are never trusted.
3. **Row Level Security**: Enabled on all 32 exposed PostgreSQL tables and `storage.objects`. Private drafts, bookmarks, reading history, notifications, and blocked users are strictly owner-isolated.
4. **XSS & Injection Prevention**: Server-side HTML allowlist sanitizer (`app/core/sanitize.py`) + client DOMPurify-style DOM sanitizer + parameterized PostgREST queries + CSP headers (`frame-ancestors 'none'`).
5. **No Forbidden Dependencies**: Zero Firebase, zero Razorpay, zero hardcoded secrets, zero simulated production auth.
6. **Abuse Prevention**: Sliding-window global and AI rate limiting, 30s request timeouts, deduplicated 30-minute article view window, optimistic concurrency check on article autosave.
7. **Cache Isolation**: Logout and account switches clear all in-memory user state and close Realtime channels.

## Reporting Vulnerabilities
Please contact the repository maintainers privately before disclosing security issues publicly. Never commit `.env` files or `sb_secret_` keys.
