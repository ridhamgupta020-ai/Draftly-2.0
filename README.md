# Draftly 2.0

**Where ideas become stories.** — *Draft it. Publish it. Grow it.*

Draftly 2.0 is a completely fresh, full-stack blogging, digital publishing, and creator platform built with **Vite + HTML5/CSS3/ES Modules**, **Python FastAPI**, and **Hosted Supabase** (PostgreSQL 17, Auth, Storage, Realtime, and Edge Functions).

## Architecture Overview

- **Frontend (`frontend/`)**: Responsive component-based SPA with Charcoal Black (`#141414`), Lemon Yellow (`#E5FF53`), Electric Lavender (`#AC91F6`), and White (`#FFFFFF`) design tokens, light/dark themes, WCAG 2.2 AA accessibility, and 45+ dedicated routes.
- **Backend (`backend/`)**: Async FastAPI REST API (`/api/v1`) with Supabase ES256 JWKS JWT verification, server-verified RBAC, HTML XSS sanitization, rate limiting, and OpenAPI docs (`/docs`).
- **Database & Edge (`supabase/`)**: Normalized 32-table PostgreSQL schema with Row Level Security (RLS), storage bucket policies, Realtime notifications, and Deno Edge Functions.

## Approved Project Resources

- **GitHub**: `https://github.com/ridhamgupta020-ai/Draftly-2.0`
- **Supabase Project**: `Draftly-2.0` (`jzkrcbgihfisoscucjqz`)
- **Render Backend URL**: `https://draftly-2-0.onrender.com`

## Local Setup

### 1. Environment Variables
Copy `.env.example` to `.env` (never commit `.env`) and populate private credentials as needed:
- `SUPABASE_SECRET_KEY` (optional for local public reads; required for admin suspension/account deletion/signed playback)
- `AI_PROVIDER` / `AI_API_KEY` (optional; AI assistant degrades gracefully with `503` if unset)

### 2. Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

### 4. Tests & Validation
```bash
cd backend && ruff check app tests && python3 -m pytest -v
cd frontend && npm run lint && npm test && npm run build
python3 scripts/validate_migrations.py
python3 scripts/security_scan.py
```

## Documentation Index
- [PROJECT_STATUS.md](PROJECT_STATUS.md)
- [SECURITY.md](SECURITY.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE.md)
- [API Reference](docs/API.md)
- [Supabase Setup](docs/SUPABASE_SETUP.md)
- [Authentication](docs/AUTHENTICATION.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Testing](docs/TESTING.md)
- [Changelog](docs/CHANGELOG.md)
