# Draftly 2.0 Edge Functions

All Edge Functions are version-controlled under `supabase/functions/` and **not deployed without explicit approval**.

## Functions
- `scheduled-publisher`: Calls `publish_due_scheduled_articles()` RPC to publish scheduled articles atomically once `scheduled_at <= now()`.
- `notification-dispatcher`: Inserts validated notifications with optional `idempotency_key` deduplication.
- `media-cleanup`: Audits storage objects against tracked `video_assets` records.
- `analytics-aggregator`: Computes non-destructive 24h view snapshots.

## Required Secrets (Set Privately via Supabase Dashboard / CLI)
- `EDGE_CRON_SECRET`: Shared secret passed in `x-cron-secret` header by pg_cron / scheduled invocations.
- `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`: Automatically injected in hosted Supabase Edge Function runtime.

## Recommended Schedules
- `scheduled-publisher`: Every 1 minute (`* * * * *`)
- `analytics-aggregator`: Hourly (`0 * * * *`)
- `media-cleanup`: Daily at 03:00 UTC (`0 3 * * *`)
