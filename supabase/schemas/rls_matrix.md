# Draftly 2.0 Row Level Security (RLS) Matrix

Every exposed `public.*` table has `ENABLE ROW LEVEL SECURITY` enabled in `20261228083135_initial_draftly_schema.sql`.

| Table | Read Policy | Write Policy |
| --- | --- | --- |
| `profiles` | Public read | Owner update (cannot alter `is_suspended`) |
| `user_roles` | Self or `admin` | `admin` only (prevents self-escalation) |
| `user_settings` | Owner only | Owner only |
| `articles` | Published (`published_at <= now()`), author, mod/admin | Author (or mod/admin update) |
| `article_versions` | Author or mod/admin | Author only |
| `bookmarks`, `reading_history`, `blocked_users` | Owner only | Owner only |
| `notifications` | Owner only | Owner mark-read; inserts via server/Edge Function |
| `subscriptions`, `subscription_entitlements` | Owner or `admin` | Server/service role only |
| `content_reports` | Reporter or mod/admin | Authenticated insert; mod/admin update |
| `moderation_actions`, `audit_logs` | Mod/admin (`audit_logs`: `admin` only) | Mod/admin / server |
