# Architecture — Draftly 2.0

```text
[Browser SPA (Vite + ES Modules)]
   ├── Auth & Realtime ──────────────────▶ [Supabase Auth / Realtime / Storage]
   └── REST API Calls (Bearer JWT) ──────▶ [FastAPI Backend on Render]
                                              ├── ES256 JWKS Verification
                                              ├── Server-side RBAC & Sanitization
                                              ├── Rate Limiting & Security Headers
                                              └── User-Scoped PostgREST ──▶ [Supabase PostgreSQL 17]
```

## Key Design Decisions
- **User-Scoped Database Access**: FastAPI forwards the caller's verified Supabase JWT to PostgREST so PostgreSQL RLS enforces row ownership at the database layer as well as the API layer.
- **Narrow Service Role Usage**: `SUPABASE_SECRET_KEY` is optional at startup and used only for explicit system tasks (account deletion, user suspension, audit logging, signed video playback).
- **Provider-Independent AI & Subscriptions**: AI returns explicit `503 ai_not_configured` if no key is set. Subscriptions operate in read/foundation mode with `PAYMENTS_ENABLED=false` and zero payment gateway lock-in.
