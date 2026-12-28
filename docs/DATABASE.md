# Database Schema — Draftly 2.0

Migrations live in `supabase/migrations/`:
1. `20261228083135_initial_draftly_schema.sql`
2. `20261228083136_storage_and_realtime.sql`

## Core Entity Groups
- **Identity & Access**: `profiles`, `user_roles`, `user_settings`, `blocked_users`
- **Editorial**: `categories`, `tags`, `articles` (with `tsvector` GIN full-text index), `article_versions`, `article_tags`
- **Community**: `comments`, `likes`, `bookmarks`, `follows`, `article_views`, `reading_history`, `notifications`
- **Publications**: `publications`, `publication_members`, `publication_articles`, `publication_followers`
- **Subscriptions**: `subscription_plans`, `subscriptions`, `subscription_entitlements`
- **Video Studio**: `videos`, `video_assets`, `video_views`, `video_comments`, `video_likes`
- **AI & Governance**: `ai_usage`, `content_reports`, `moderation_actions`, `audit_logs`

## Key Triggers & RPCs
- `handle_new_user()`: Creates `profiles`, `user_settings`, and default `'reader'` role on `auth.users` signup.
- `record_article_view(...)`: Deduplicates views within a 30-minute window per `session_hash`.
- `publish_due_scheduled_articles()`: Atomically publishes due scheduled articles, creates notifications, and writes audit logs.
