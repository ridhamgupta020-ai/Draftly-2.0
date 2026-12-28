-- Draftly 2.0 initial schema: duplicate policy recovery proposal.
-- PREVIEW MODE: ROLLBACK at the end intentionally discards all changes.
-- Review notices, existing policies, migration history and schema differences
-- before changing the final ROLLBACK to COMMIT. Do not execute any portion alone.
-- Existing policies are preserved by name; their definitions are NOT validated.
-- Other original DDL (including function replacements, trigger recreation,
-- RLS enabling and grants) remains unchanged. Review before applying.
BEGIN;

-- =============================================================================
-- Draftly 2.0 — Initial Normalized PostgreSQL Schema, Triggers, RPCs & RLS
-- Target: Supabase PostgreSQL 17 (Project ref: jzkrcbgihfisoscucjqz)
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- -----------------------------------------------------------------------------
-- 1. Domain Enums
-- -----------------------------------------------------------------------------
DO $$ BEGIN
    CREATE TYPE public.app_role AS ENUM (
        'reader',
        'author',
        'publication_editor',
        'moderator',
        'admin'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE public.article_status AS ENUM (
        'draft',
        'scheduled',
        'published',
        'archived'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE public.video_status AS ENUM (
        'draft',
        'published',
        'archived'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE public.publication_role AS ENUM (
        'owner',
        'editor',
        'writer'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE public.submission_status AS ENUM (
        'pending',
        'approved',
        'rejected'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE public.subscription_status AS ENUM (
        'inactive',
        'trialing',
        'active',
        'past_due',
        'canceled'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE public.report_status AS ENUM (
        'open',
        'reviewing',
        'resolved',
        'dismissed'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
    CREATE TYPE public.report_target_type AS ENUM (
        'article',
        'comment',
        'video',
        'video_comment',
        'user'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

-- -----------------------------------------------------------------------------
-- 2. Common Trigger Utilities
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := timezone('utc', now());
    RETURN NEW;
END;
$$;

-- -----------------------------------------------------------------------------
-- 3. Identity, Roles & Settings
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.profiles (
    id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    username text NOT NULL UNIQUE,
    display_name text NOT NULL,
    bio text NOT NULL DEFAULT '',
    avatar_url text,
    cover_url text,
    website_url text,
    location text,
    expertise_tags text[] NOT NULL DEFAULT '{}',
    is_onboarded boolean NOT NULL DEFAULT false,
    is_suspended boolean NOT NULL DEFAULT false,
    suspended_until timestamptz,
    followers_count integer NOT NULL DEFAULT 0 CHECK (followers_count >= 0),
    following_count integer NOT NULL DEFAULT 0 CHECK (following_count >= 0),
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT username_format_chk CHECK (username ~ '^[a-z0-9_]{3,32}$'),
    CONSTRAINT display_name_len_chk CHECK (char_length(display_name) BETWEEN 1 AND 80)
);

CREATE INDEX IF NOT EXISTS idx_profiles_username_trgm ON public.profiles USING gin (username gin_trgm_ops);
CREATE INDEX IF NOT EXISTS idx_profiles_display_name_trgm ON public.profiles USING gin (display_name gin_trgm_ops);

CREATE TABLE IF NOT EXISTS public.user_roles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    role public.app_role NOT NULL DEFAULT 'reader',
    granted_by uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_user_role UNIQUE (user_id, role)
);

CREATE INDEX IF NOT EXISTS idx_user_roles_user_id ON public.user_roles (user_id);

CREATE TABLE IF NOT EXISTS public.user_settings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    theme_preference text NOT NULL DEFAULT 'system' CHECK (theme_preference IN ('system', 'light', 'dark')),
    email_notifications boolean NOT NULL DEFAULT true,
    realtime_notifications boolean NOT NULL DEFAULT true,
    notify_new_follower boolean NOT NULL DEFAULT true,
    notify_article_like boolean NOT NULL DEFAULT true,
    notify_comment boolean NOT NULL DEFAULT true,
    notify_publication boolean NOT NULL DEFAULT true,
    show_reading_history boolean NOT NULL DEFAULT true,
    allow_direct_mentions boolean NOT NULL DEFAULT true,
    profile_visibility text NOT NULL DEFAULT 'public' CHECK (profile_visibility IN ('public', 'followers', 'private')),
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

-- -----------------------------------------------------------------------------
-- 4. Categories, Tags & Articles
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.categories (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slug text NOT NULL UNIQUE,
    name text NOT NULL UNIQUE,
    description text NOT NULL DEFAULT '',
    accent_color text NOT NULL DEFAULT '#AC91F6',
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT category_slug_chk CHECK (slug ~ '^[a-z0-9-]+$')
);

CREATE TABLE IF NOT EXISTS public.tags (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slug text NOT NULL UNIQUE,
    name text NOT NULL UNIQUE,
    usage_count integer NOT NULL DEFAULT 0 CHECK (usage_count >= 0),
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT tag_slug_chk CHECK (slug ~ '^[a-z0-9-]+$')
);

CREATE INDEX IF NOT EXISTS idx_tags_name_trgm ON public.tags USING gin (name gin_trgm_ops);

CREATE TABLE IF NOT EXISTS public.articles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    author_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    category_id uuid REFERENCES public.categories(id) ON DELETE SET NULL,
    slug text NOT NULL UNIQUE,
    title text NOT NULL,
    subtitle text NOT NULL DEFAULT '',
    excerpt text NOT NULL DEFAULT '',
    content_markdown text NOT NULL DEFAULT '',
    content_html text NOT NULL DEFAULT '',
    cover_image_url text,
    seo_title text,
    seo_description text,
    canonical_url text,
    status public.article_status NOT NULL DEFAULT 'draft',
    is_premium boolean NOT NULL DEFAULT false,
    word_count integer NOT NULL DEFAULT 0 CHECK (word_count >= 0),
    reading_time_minutes integer NOT NULL DEFAULT 1 CHECK (reading_time_minutes >= 1),
    views_count integer NOT NULL DEFAULT 0 CHECK (views_count >= 0),
    likes_count integer NOT NULL DEFAULT 0 CHECK (likes_count >= 0),
    comments_count integer NOT NULL DEFAULT 0 CHECK (comments_count >= 0),
    bookmarks_count integer NOT NULL DEFAULT 0 CHECK (bookmarks_count >= 0),
    scheduled_at timestamptz,
    published_at timestamptz,
    archived_at timestamptz,
    last_autosaved_at timestamptz,
    search_vector tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(subtitle, '')), 'B') ||
        setweight(to_tsvector('english', coalesce(excerpt, '')), 'C') ||
        setweight(to_tsvector('english', coalesce(content_markdown, '')), 'D')
    ) STORED,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT article_slug_chk CHECK (slug ~ '^[a-z0-9-]+$'),
    CONSTRAINT article_title_len_chk CHECK (char_length(title) BETWEEN 1 AND 220),
    CONSTRAINT scheduled_requires_time_chk CHECK (
        (status <> 'scheduled') OR (scheduled_at IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_articles_author_status ON public.articles (author_id, status);
CREATE INDEX IF NOT EXISTS idx_articles_published_at ON public.articles (published_at DESC) WHERE status = 'published';
CREATE INDEX IF NOT EXISTS idx_articles_scheduled_due ON public.articles (scheduled_at) WHERE status = 'scheduled';
CREATE INDEX IF NOT EXISTS idx_articles_category ON public.articles (category_id) WHERE status = 'published';
CREATE INDEX IF NOT EXISTS idx_articles_search_vector ON public.articles USING gin (search_vector);

CREATE TABLE IF NOT EXISTS public.article_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    editor_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    version_number integer NOT NULL CHECK (version_number >= 1),
    title text NOT NULL,
    subtitle text NOT NULL DEFAULT '',
    content_markdown text NOT NULL DEFAULT '',
    content_html text NOT NULL DEFAULT '',
    change_summary text NOT NULL DEFAULT 'Autosave snapshot',
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_article_version_number UNIQUE (article_id, version_number)
);

CREATE INDEX IF NOT EXISTS idx_article_versions_article ON public.article_versions (article_id, version_number DESC);

CREATE TABLE IF NOT EXISTS public.article_tags (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    tag_id uuid NOT NULL REFERENCES public.tags(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_article_tag UNIQUE (article_id, tag_id)
);

CREATE INDEX IF NOT EXISTS idx_article_tags_tag ON public.article_tags (tag_id);

-- -----------------------------------------------------------------------------
-- 5. Community: Comments, Likes, Bookmarks, Follows, Blocks, History, Views
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.comments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    author_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    parent_id uuid REFERENCES public.comments(id) ON DELETE CASCADE,
    body text NOT NULL,
    is_edited boolean NOT NULL DEFAULT false,
    is_deleted boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT comment_body_len_chk CHECK (char_length(body) BETWEEN 1 AND 5000)
);

CREATE INDEX IF NOT EXISTS idx_comments_article_created ON public.comments (article_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_comments_parent ON public.comments (parent_id);

CREATE TABLE IF NOT EXISTS public.likes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_article_like UNIQUE (article_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_likes_user ON public.likes (user_id);

CREATE TABLE IF NOT EXISTS public.bookmarks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    note text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_article_bookmark UNIQUE (article_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_bookmarks_user_created ON public.bookmarks (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.follows (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    follower_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    following_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT no_self_follow_chk CHECK (follower_id <> following_id),
    CONSTRAINT uq_follow_pair UNIQUE (follower_id, following_id)
);

CREATE INDEX IF NOT EXISTS idx_follows_following ON public.follows (following_id);

CREATE TABLE IF NOT EXISTS public.blocked_users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    blocker_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    blocked_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    reason text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT no_self_block_chk CHECK (blocker_id <> blocked_id),
    CONSTRAINT uq_block_pair UNIQUE (blocker_id, blocked_id)
);

CREATE TABLE IF NOT EXISTS public.article_views (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    viewer_id uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
    session_hash text NOT NULL,
    read_seconds integer NOT NULL DEFAULT 0 CHECK (read_seconds >= 0),
    viewed_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_article_views_article_time ON public.article_views (article_id, viewed_at DESC);
CREATE INDEX IF NOT EXISTS idx_article_views_dedup ON public.article_views (article_id, session_hash, viewed_at DESC);

CREATE TABLE IF NOT EXISTS public.reading_history (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    progress_percent integer NOT NULL DEFAULT 0 CHECK (progress_percent BETWEEN 0 AND 100),
    last_read_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_reading_history_user_article UNIQUE (user_id, article_id)
);

CREATE INDEX IF NOT EXISTS idx_reading_history_user_recent ON public.reading_history (user_id, last_read_at DESC);

-- -----------------------------------------------------------------------------
-- 6. Publications
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.publications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    slug text NOT NULL UNIQUE,
    name text NOT NULL,
    tagline text NOT NULL DEFAULT '',
    description text NOT NULL DEFAULT '',
    logo_url text,
    cover_url text,
    followers_count integer NOT NULL DEFAULT 0 CHECK (followers_count >= 0),
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT publication_slug_chk CHECK (slug ~ '^[a-z0-9-]+$'),
    CONSTRAINT publication_name_len_chk CHECK (char_length(name) BETWEEN 2 AND 100)
);

CREATE INDEX IF NOT EXISTS idx_publications_name_trgm ON public.publications USING gin (name gin_trgm_ops);

CREATE TABLE IF NOT EXISTS public.publication_members (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    publication_id uuid NOT NULL REFERENCES public.publications(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    role public.publication_role NOT NULL DEFAULT 'writer',
    invited_by uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
    accepted_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_publication_member UNIQUE (publication_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_publication_members_user ON public.publication_members (user_id);

CREATE TABLE IF NOT EXISTS public.publication_articles (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    publication_id uuid NOT NULL REFERENCES public.publications(id) ON DELETE CASCADE,
    article_id uuid NOT NULL REFERENCES public.articles(id) ON DELETE CASCADE,
    submitted_by uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    reviewed_by uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
    status public.submission_status NOT NULL DEFAULT 'pending',
    review_note text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_publication_article UNIQUE (publication_id, article_id)
);

CREATE TABLE IF NOT EXISTS public.publication_followers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    publication_id uuid NOT NULL REFERENCES public.publications(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_publication_follower UNIQUE (publication_id, user_id)
);

-- -----------------------------------------------------------------------------
-- 7. Provider-Independent Subscriptions (Strictly No Razorpay)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.subscription_plans (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code text NOT NULL UNIQUE,
    name text NOT NULL,
    description text NOT NULL DEFAULT '',
    price_cents integer NOT NULL DEFAULT 0 CHECK (price_cents >= 0),
    currency text NOT NULL DEFAULT 'USD',
    billing_interval text NOT NULL DEFAULT 'month' CHECK (billing_interval IN ('free', 'month', 'year')),
    features jsonb NOT NULL DEFAULT '[]'::jsonb,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.subscriptions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    plan_id uuid NOT NULL REFERENCES public.subscription_plans(id) ON DELETE RESTRICT,
    status public.subscription_status NOT NULL DEFAULT 'inactive',
    provider text NOT NULL DEFAULT 'unconfigured',
    external_subscription_id text,
    current_period_start timestamptz,
    current_period_end timestamptz,
    cancel_at_period_end boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_subscriptions_user_status ON public.subscriptions (user_id, status);

CREATE TABLE IF NOT EXISTS public.subscription_entitlements (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    subscription_id uuid REFERENCES public.subscriptions(id) ON DELETE CASCADE,
    entitlement_key text NOT NULL,
    is_active boolean NOT NULL DEFAULT false,
    expires_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_user_entitlement UNIQUE (user_id, entitlement_key)
);

-- -----------------------------------------------------------------------------
-- 8. Video Creator Studio
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.videos (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    creator_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    slug text NOT NULL UNIQUE,
    title text NOT NULL,
    description text NOT NULL DEFAULT '',
    tags text[] NOT NULL DEFAULT '{}',
    status public.video_status NOT NULL DEFAULT 'draft',
    thumbnail_url text,
    duration_seconds integer NOT NULL DEFAULT 0 CHECK (duration_seconds >= 0),
    views_count integer NOT NULL DEFAULT 0 CHECK (views_count >= 0),
    likes_count integer NOT NULL DEFAULT 0 CHECK (likes_count >= 0),
    comments_count integer NOT NULL DEFAULT 0 CHECK (comments_count >= 0),
    published_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT video_slug_chk CHECK (slug ~ '^[a-z0-9-]+$'),
    CONSTRAINT video_title_len_chk CHECK (char_length(title) BETWEEN 1 AND 200)
);

CREATE INDEX IF NOT EXISTS idx_videos_creator_status ON public.videos (creator_id, status);
CREATE INDEX IF NOT EXISTS idx_videos_published ON public.videos (published_at DESC) WHERE status = 'published';

CREATE TABLE IF NOT EXISTS public.video_assets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    video_id uuid NOT NULL REFERENCES public.videos(id) ON DELETE CASCADE,
    owner_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    storage_bucket text NOT NULL,
    storage_path text NOT NULL,
    mime_type text NOT NULL,
    file_size_bytes bigint NOT NULL CHECK (file_size_bytes > 0),
    is_primary boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.video_views (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    video_id uuid NOT NULL REFERENCES public.videos(id) ON DELETE CASCADE,
    viewer_id uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
    session_hash text NOT NULL,
    watch_seconds integer NOT NULL DEFAULT 0 CHECK (watch_seconds >= 0),
    viewed_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_video_views_dedup ON public.video_views (video_id, session_hash, viewed_at DESC);

CREATE TABLE IF NOT EXISTS public.video_comments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    video_id uuid NOT NULL REFERENCES public.videos(id) ON DELETE CASCADE,
    author_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    parent_id uuid REFERENCES public.video_comments(id) ON DELETE CASCADE,
    body text NOT NULL,
    is_deleted boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT video_comment_body_len_chk CHECK (char_length(body) BETWEEN 1 AND 3000)
);

CREATE TABLE IF NOT EXISTS public.video_likes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    video_id uuid NOT NULL REFERENCES public.videos(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    CONSTRAINT uq_video_like UNIQUE (video_id, user_id)
);

-- -----------------------------------------------------------------------------
-- 9. Notifications, AI Usage, Moderation & Audit Logs
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.notifications (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    actor_id uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
    type text NOT NULL CHECK (type IN (
        'new_follower',
        'article_like',
        'comment',
        'comment_reply',
        'publication_invite',
        'scheduled_published',
        'moderation_update',
        'subscription_update'
    )),
    title text NOT NULL,
    message text NOT NULL DEFAULT '',
    action_url text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    is_read boolean NOT NULL DEFAULT false,
    read_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_unread ON public.notifications (user_id, is_read, created_at DESC);

CREATE TABLE IF NOT EXISTS public.ai_usage (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    action_type text NOT NULL,
    provider text NOT NULL,
    model text NOT NULL,
    prompt_tokens integer NOT NULL DEFAULT 0 CHECK (prompt_tokens >= 0),
    completion_tokens integer NOT NULL DEFAULT 0 CHECK (completion_tokens >= 0),
    status text NOT NULL DEFAULT 'success' CHECK (status IN ('success', 'unavailable', 'error', 'rate_limited')),
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_ai_usage_user_time ON public.ai_usage (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.content_reports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    reporter_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    target_type public.report_target_type NOT NULL,
    target_id uuid NOT NULL,
    reason text NOT NULL,
    details text NOT NULL DEFAULT '',
    status public.report_status NOT NULL DEFAULT 'open',
    resolved_by uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
    resolved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now()),
    updated_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_content_reports_status ON public.content_reports (status, created_at DESC);

CREATE TABLE IF NOT EXISTS public.moderation_actions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    moderator_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    target_type public.report_target_type NOT NULL,
    target_id uuid NOT NULL,
    action text NOT NULL,
    reason text NOT NULL DEFAULT '',
    report_id uuid REFERENCES public.content_reports(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE TABLE IF NOT EXISTS public.audit_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_id uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
    event_type text NOT NULL,
    resource_type text NOT NULL,
    resource_id text,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
    ip_hash text,
    created_at timestamptz NOT NULL DEFAULT timezone('utc', now())
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON public.audit_logs (created_at DESC);

-- -----------------------------------------------------------------------------
-- 10. Updated-At Triggers
-- -----------------------------------------------------------------------------
DO $$
DECLARE
    tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'profiles', 'user_roles', 'user_settings', 'categories', 'tags',
        'articles', 'article_versions', 'comments', 'bookmarks', 'reading_history',
        'publications', 'publication_members', 'publication_articles',
        'subscription_plans', 'subscriptions', 'subscription_entitlements',
        'videos', 'video_assets', 'video_comments', 'notifications', 'content_reports'
    ]
    LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS trg_%I_updated_at ON public.%I;
             CREATE TRIGGER trg_%I_updated_at
             BEFORE UPDATE ON public.%I
             FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();',
            tbl, tbl, tbl, tbl
        );
    END LOOP;
END $$;

-- -----------------------------------------------------------------------------
-- 11. Security Helper Functions (SECURITY DEFINER)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.has_role(target_user_id uuid, required_role public.app_role)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT CASE
        WHEN target_user_id IS NULL THEN false
        ELSE EXISTS (
            SELECT 1
            FROM public.user_roles ur
            WHERE ur.user_id = target_user_id
              AND ur.role = required_role
        )
    END;
$$;

CREATE OR REPLACE FUNCTION public.is_admin_or_mod(target_user_id uuid)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT CASE
        WHEN target_user_id IS NULL THEN false
        ELSE EXISTS (
            SELECT 1
            FROM public.user_roles ur
            WHERE ur.user_id = target_user_id
              AND ur.role IN ('admin', 'moderator')
        )
    END;
$$;

CREATE OR REPLACE FUNCTION public.is_publication_member(
    pub_id uuid,
    target_user_id uuid,
    allowed_roles public.publication_role[]
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT CASE
        WHEN target_user_id IS NULL THEN false
        ELSE EXISTS (
            SELECT 1
            FROM public.publication_members pm
            WHERE pm.publication_id = pub_id
              AND pm.user_id = target_user_id
              AND pm.accepted_at IS NOT NULL
              AND pm.role = ANY(allowed_roles)
        )
    END;
$$;

CREATE OR REPLACE FUNCTION public.has_active_entitlement(target_user_id uuid, entitlement text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT CASE
        WHEN target_user_id IS NULL THEN false
        ELSE EXISTS (
            SELECT 1
            FROM public.subscription_entitlements se
            WHERE se.user_id = target_user_id
              AND se.entitlement_key = entitlement
              AND se.is_active = true
              AND (se.expires_at IS NULL OR se.expires_at > timezone('utc', now()))
        )
    END;
$$;

-- -----------------------------------------------------------------------------
-- 12. Auth Signup Trigger & Counter Triggers
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    base_username text;
    final_username text;
    display_text text;
BEGIN
    base_username := lower(regexp_replace(coalesce(
        NEW.raw_user_meta_data ->> 'username',
        split_part(coalesce(NEW.email, 'writer'), '@', 1)
    ), '[^a-z0-9_]', '_', 'g'));
    base_username := left(regexp_replace(base_username, '^_+|_+$', '', 'g'), 22);
    IF char_length(base_username) < 3 THEN
        base_username := 'writer';
    END IF;
    final_username := base_username || '_' || substr(replace(NEW.id::text, '-', ''), 1, 6);

    display_text := coalesce(
        nullif(trim(NEW.raw_user_meta_data ->> 'full_name'), ''),
        nullif(trim(NEW.raw_user_meta_data ->> 'name'), ''),
        final_username
    );

    INSERT INTO public.profiles (id, username, display_name, avatar_url)
    VALUES (
        NEW.id,
        final_username,
        left(display_text, 80),
        NEW.raw_user_meta_data ->> 'avatar_url'
    )
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.user_settings (user_id)
    VALUES (NEW.id)
    ON CONFLICT (user_id) DO NOTHING;

    -- Always assign least-privilege default role; never trust client metadata
    INSERT INTO public.user_roles (user_id, role)
    VALUES (NEW.id, 'reader')
    ON CONFLICT (user_id, role) DO NOTHING;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
AFTER INSERT ON auth.users
FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

CREATE OR REPLACE FUNCTION public.sync_article_like_count()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE public.articles SET likes_count = likes_count + 1 WHERE id = NEW.article_id;
    ELSIF TG_OP = 'DELETE' THEN
        UPDATE public.articles SET likes_count = GREATEST(0, likes_count - 1) WHERE id = OLD.article_id;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_likes_counter ON public.likes;
CREATE TRIGGER trg_likes_counter
AFTER INSERT OR DELETE ON public.likes
FOR EACH ROW EXECUTE FUNCTION public.sync_article_like_count();

CREATE OR REPLACE FUNCTION public.sync_article_bookmark_count()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE public.articles SET bookmarks_count = bookmarks_count + 1 WHERE id = NEW.article_id;
    ELSIF TG_OP = 'DELETE' THEN
        UPDATE public.articles SET bookmarks_count = GREATEST(0, bookmarks_count - 1) WHERE id = OLD.article_id;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_bookmarks_counter ON public.bookmarks;
CREATE TRIGGER trg_bookmarks_counter
AFTER INSERT OR DELETE ON public.bookmarks
FOR EACH ROW EXECUTE FUNCTION public.sync_article_bookmark_count();

CREATE OR REPLACE FUNCTION public.sync_article_comment_count()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'INSERT' AND NOT NEW.is_deleted THEN
        UPDATE public.articles SET comments_count = comments_count + 1 WHERE id = NEW.article_id;
    ELSIF TG_OP = 'DELETE' AND NOT OLD.is_deleted THEN
        UPDATE public.articles SET comments_count = GREATEST(0, comments_count - 1) WHERE id = OLD.article_id;
    ELSIF TG_OP = 'UPDATE' AND OLD.is_deleted IS DISTINCT FROM NEW.is_deleted THEN
        IF NEW.is_deleted THEN
            UPDATE public.articles SET comments_count = GREATEST(0, comments_count - 1) WHERE id = NEW.article_id;
        ELSE
            UPDATE public.articles SET comments_count = comments_count + 1 WHERE id = NEW.article_id;
        END IF;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_comments_counter ON public.comments;
CREATE TRIGGER trg_comments_counter
AFTER INSERT OR UPDATE OR DELETE ON public.comments
FOR EACH ROW EXECUTE FUNCTION public.sync_article_comment_count();

CREATE OR REPLACE FUNCTION public.sync_follow_counts()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE public.profiles SET following_count = following_count + 1 WHERE id = NEW.follower_id;
        UPDATE public.profiles SET followers_count = followers_count + 1 WHERE id = NEW.following_id;
    ELSIF TG_OP = 'DELETE' THEN
        UPDATE public.profiles SET following_count = GREATEST(0, following_count - 1) WHERE id = OLD.follower_id;
        UPDATE public.profiles SET followers_count = GREATEST(0, followers_count - 1) WHERE id = OLD.following_id;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_follows_counter ON public.follows;
CREATE TRIGGER trg_follows_counter
AFTER INSERT OR DELETE ON public.follows
FOR EACH ROW EXECUTE FUNCTION public.sync_follow_counts();

CREATE OR REPLACE FUNCTION public.sync_video_engagement_counts()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF TG_TABLE_NAME = 'video_likes' THEN
        IF TG_OP = 'INSERT' THEN
            UPDATE public.videos SET likes_count = likes_count + 1 WHERE id = NEW.video_id;
        ELSIF TG_OP = 'DELETE' THEN
            UPDATE public.videos SET likes_count = GREATEST(0, likes_count - 1) WHERE id = OLD.video_id;
        END IF;
    ELSIF TG_TABLE_NAME = 'video_comments' THEN
        IF TG_OP = 'INSERT' AND NOT NEW.is_deleted THEN
            UPDATE public.videos SET comments_count = comments_count + 1 WHERE id = NEW.video_id;
        ELSIF TG_OP = 'DELETE' AND NOT OLD.is_deleted THEN
            UPDATE public.videos SET comments_count = GREATEST(0, comments_count - 1) WHERE id = OLD.video_id;
        END IF;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_video_likes_counter ON public.video_likes;
CREATE TRIGGER trg_video_likes_counter
AFTER INSERT OR DELETE ON public.video_likes
FOR EACH ROW EXECUTE FUNCTION public.sync_video_engagement_counts();

DROP TRIGGER IF EXISTS trg_video_comments_counter ON public.video_comments;
CREATE TRIGGER trg_video_comments_counter
AFTER INSERT OR DELETE ON public.video_comments
FOR EACH ROW EXECUTE FUNCTION public.sync_video_engagement_counts();

-- -----------------------------------------------------------------------------
-- 13. Transactional RPCs
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.record_article_view(
    p_article_id uuid,
    p_viewer_id uuid,
    p_session_hash text,
    p_read_seconds integer DEFAULT 0
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    recent_exists boolean;
    article_pub boolean;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM public.articles a
        WHERE a.id = p_article_id
          AND a.status = 'published'
          AND (a.published_at IS NULL OR a.published_at <= timezone('utc', now()))
    ) INTO article_pub;

    IF NOT article_pub THEN
        RETURN false;
    END IF;

    -- Anti-inflation window: ignore duplicate view from same session hash within 30 minutes
    SELECT EXISTS (
        SELECT 1
        FROM public.article_views av
        WHERE av.article_id = p_article_id
          AND av.session_hash = p_session_hash
          AND av.viewed_at > timezone('utc', now()) - interval '30 minutes'
    ) INTO recent_exists;

    IF recent_exists THEN
        RETURN false;
    END IF;

    INSERT INTO public.article_views (article_id, viewer_id, session_hash, read_seconds)
    VALUES (p_article_id, p_viewer_id, p_session_hash, GREATEST(0, coalesce(p_read_seconds, 0)));

    UPDATE public.articles
    SET views_count = views_count + 1
    WHERE id = p_article_id;

    RETURN true;
END;
$$;

CREATE OR REPLACE FUNCTION public.publish_due_scheduled_articles()
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    published_count integer := 0;
    rec record;
BEGIN
    FOR rec IN
        UPDATE public.articles
        SET status = 'published',
            published_at = coalesce(scheduled_at, timezone('utc', now())),
            updated_at = timezone('utc', now())
        WHERE status = 'scheduled'
          AND scheduled_at IS NOT NULL
          AND scheduled_at <= timezone('utc', now())
        RETURNING id, author_id, title, slug
    LOOP
        published_count := published_count + 1;

        INSERT INTO public.notifications (user_id, actor_id, type, title, message, action_url, metadata)
        VALUES (
            rec.author_id,
            rec.author_id,
            'scheduled_published',
            'Scheduled story published',
            'Your scheduled story "' || rec.title || '" is now live.',
            '/articles/' || rec.slug,
            jsonb_build_object('article_id', rec.id, 'slug', rec.slug)
        );

        INSERT INTO public.audit_logs (actor_id, event_type, resource_type, resource_id, metadata)
        VALUES (
            rec.author_id,
            'article.scheduled_published',
            'article',
            rec.id::text,
            jsonb_build_object('slug', rec.slug)
        );
    END LOOP;

    RETURN published_count;
END;
$$;

-- -----------------------------------------------------------------------------
-- 14. Seed Core Categories & Free/Premium Plan Definitions (Idempotent)
-- -----------------------------------------------------------------------------
INSERT INTO public.categories (slug, name, description, accent_color)
VALUES
    ('engineering', 'Engineering', 'Systems design, web architecture, AI engineering, and developer craft.', '#AC91F6'),
    ('design', 'Design', 'Typography, product design, accessibility, and visual storytelling.', '#E5FF53'),
    ('culture', 'Culture', 'Essays on digital media, independent publishing, and creative work.', '#AC91F6'),
    ('science', 'Science', 'Research deep dives, climate, biotech, and empirical discovery.', '#E5FF53'),
    ('business', 'Business', 'Creator economics, independent media, and sustainable products.', '#AC91F6')
ON CONFLICT (slug) DO NOTHING;

INSERT INTO public.subscription_plans (code, name, description, price_cents, currency, billing_interval, features, is_active)
VALUES
    (
        'free',
        'Reader Free',
        'Read public stories, follow authors, bookmark reads, and join community discussions.',
        0,
        'USD',
        'free',
        '["Public articles & videos", "Bookmarks & reading history", "Comments & reactions", "Creator studio access"]'::jsonb,
        true
    ),
    (
        'draftly_plus_monthly',
        'Draftly Plus',
        'Unlock member-only deep dives, extended AI writing quota, and creator analytics exports. Payment collection disabled until provider approval.',
        900,
        'USD',
        'month',
        '["Premium member-only stories", "Extended AI writing assistant quota", "Publication analytics CSV exports", "Priority scheduled publishing"]'::jsonb,
        true
    )
ON CONFLICT (code) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 15. Row Level Security (Enabled on ALL Exposed Application Tables)
-- -----------------------------------------------------------------------------
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tags ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.articles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.article_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.article_tags ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.likes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bookmarks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.follows ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.blocked_users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.article_views ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reading_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.publications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.publication_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.publication_articles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.publication_followers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subscription_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subscription_entitlements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.videos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.video_assets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.video_views ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.video_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.video_likes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ai_usage ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.content_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.moderation_actions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- Profiles
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'profiles'
          AND policyname = 'profiles_public_read'
    ) THEN
        CREATE POLICY profiles_public_read ON public.profiles
            FOR SELECT USING (true);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.profiles.profiles_public_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'profiles'
          AND policyname = 'profiles_owner_update'
    ) THEN
        CREATE POLICY profiles_owner_update ON public.profiles
            FOR UPDATE USING (auth.uid() = id)
            WITH CHECK (auth.uid() = id AND is_suspended = (SELECT p.is_suspended FROM public.profiles p WHERE p.id = auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.profiles.profiles_owner_update; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- User Roles (Never allow self-assignment of elevated roles)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'user_roles'
          AND policyname = 'user_roles_self_or_admin_read'
    ) THEN
        CREATE POLICY user_roles_self_or_admin_read ON public.user_roles
            FOR SELECT USING (auth.uid() = user_id OR public.has_role(auth.uid(), 'admin'));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.user_roles.user_roles_self_or_admin_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'user_roles'
          AND policyname = 'user_roles_admin_manage'
    ) THEN
        CREATE POLICY user_roles_admin_manage ON public.user_roles
            FOR ALL USING (public.has_role(auth.uid(), 'admin'))
            WITH CHECK (public.has_role(auth.uid(), 'admin'));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.user_roles.user_roles_admin_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- User Settings (Private)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'user_settings'
          AND policyname = 'user_settings_owner_all'
    ) THEN
        CREATE POLICY user_settings_owner_all ON public.user_settings
            FOR ALL USING (auth.uid() = user_id)
            WITH CHECK (auth.uid() = user_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.user_settings.user_settings_owner_all; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Categories & Tags
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'categories'
          AND policyname = 'categories_public_read'
    ) THEN
        CREATE POLICY categories_public_read ON public.categories FOR SELECT USING (true);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.categories.categories_public_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'categories'
          AND policyname = 'categories_admin_write'
    ) THEN
        CREATE POLICY categories_admin_write ON public.categories
            FOR ALL USING (public.has_role(auth.uid(), 'admin'))
            WITH CHECK (public.has_role(auth.uid(), 'admin'));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.categories.categories_admin_write; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'tags'
          AND policyname = 'tags_public_read'
    ) THEN
        CREATE POLICY tags_public_read ON public.tags FOR SELECT USING (true);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.tags.tags_public_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'tags'
          AND policyname = 'tags_authenticated_insert'
    ) THEN
        CREATE POLICY tags_authenticated_insert ON public.tags
            FOR INSERT WITH CHECK (auth.uid() IS NOT NULL);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.tags.tags_authenticated_insert; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Articles (Scheduled & draft articles NEVER visible publicly before published_at)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'articles'
          AND policyname = 'articles_public_or_owner_read'
    ) THEN
        CREATE POLICY articles_public_or_owner_read ON public.articles
            FOR SELECT USING (
                (
                    status = 'published'
                    AND (published_at IS NULL OR published_at <= timezone('utc', now()))
                )
                OR author_id = auth.uid()
                OR public.is_admin_or_mod(auth.uid())
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.articles.articles_public_or_owner_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'articles'
          AND policyname = 'articles_author_insert'
    ) THEN
        CREATE POLICY articles_author_insert ON public.articles
            FOR INSERT WITH CHECK (auth.uid() = author_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.articles.articles_author_insert; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'articles'
          AND policyname = 'articles_author_or_mod_update'
    ) THEN
        CREATE POLICY articles_author_or_mod_update ON public.articles
            FOR UPDATE USING (auth.uid() = author_id OR public.is_admin_or_mod(auth.uid()))
            WITH CHECK (auth.uid() = author_id OR public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.articles.articles_author_or_mod_update; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'articles'
          AND policyname = 'articles_author_or_admin_delete'
    ) THEN
        CREATE POLICY articles_author_or_admin_delete ON public.articles
            FOR DELETE USING (auth.uid() = author_id OR public.has_role(auth.uid(), 'admin'));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.articles.articles_author_or_admin_delete; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Article Versions (Private to author and moderators/admins)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'article_versions'
          AND policyname = 'article_versions_owner_read'
    ) THEN
        CREATE POLICY article_versions_owner_read ON public.article_versions
            FOR SELECT USING (
                EXISTS (
                    SELECT 1 FROM public.articles a
                    WHERE a.id = article_id AND (a.author_id = auth.uid() OR public.is_admin_or_mod(auth.uid()))
                )
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.article_versions.article_versions_owner_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'article_versions'
          AND policyname = 'article_versions_owner_insert'
    ) THEN
        CREATE POLICY article_versions_owner_insert ON public.article_versions
            FOR INSERT WITH CHECK (
                auth.uid() = editor_id AND EXISTS (
                    SELECT 1 FROM public.articles a WHERE a.id = article_id AND a.author_id = auth.uid()
                )
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.article_versions.article_versions_owner_insert; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Article Tags
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'article_tags'
          AND policyname = 'article_tags_read'
    ) THEN
        CREATE POLICY article_tags_read ON public.article_tags
            FOR SELECT USING (
                EXISTS (
                    SELECT 1 FROM public.articles a
                    WHERE a.id = article_id
                      AND ((a.status = 'published' AND (a.published_at IS NULL OR a.published_at <= timezone('utc', now()))) OR a.author_id = auth.uid())
                )
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.article_tags.article_tags_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'article_tags'
          AND policyname = 'article_tags_author_manage'
    ) THEN
        CREATE POLICY article_tags_author_manage ON public.article_tags
            FOR ALL USING (
                EXISTS (SELECT 1 FROM public.articles a WHERE a.id = article_id AND a.author_id = auth.uid())
            )
            WITH CHECK (
                EXISTS (SELECT 1 FROM public.articles a WHERE a.id = article_id AND a.author_id = auth.uid())
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.article_tags.article_tags_author_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Comments
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comments'
          AND policyname = 'comments_public_read'
    ) THEN
        CREATE POLICY comments_public_read ON public.comments
            FOR SELECT USING (
                EXISTS (
                    SELECT 1 FROM public.articles a
                    WHERE a.id = article_id
                      AND ((a.status = 'published' AND (a.published_at IS NULL OR a.published_at <= timezone('utc', now()))) OR a.author_id = auth.uid())
                )
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.comments.comments_public_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comments'
          AND policyname = 'comments_author_insert'
    ) THEN
        CREATE POLICY comments_author_insert ON public.comments
            FOR INSERT WITH CHECK (auth.uid() = author_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.comments.comments_author_insert; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comments'
          AND policyname = 'comments_author_or_mod_update'
    ) THEN
        CREATE POLICY comments_author_or_mod_update ON public.comments
            FOR UPDATE USING (auth.uid() = author_id OR public.is_admin_or_mod(auth.uid()))
            WITH CHECK (auth.uid() = author_id OR public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.comments.comments_author_or_mod_update; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comments'
          AND policyname = 'comments_author_or_mod_delete'
    ) THEN
        CREATE POLICY comments_author_or_mod_delete ON public.comments
            FOR DELETE USING (auth.uid() = author_id OR public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.comments.comments_author_or_mod_delete; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Likes
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'likes'
          AND policyname = 'likes_public_read'
    ) THEN
        CREATE POLICY likes_public_read ON public.likes FOR SELECT USING (true);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.likes.likes_public_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'likes'
          AND policyname = 'likes_owner_manage'
    ) THEN
        CREATE POLICY likes_owner_manage ON public.likes
            FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.likes.likes_owner_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Bookmarks (Strictly Private)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'bookmarks'
          AND policyname = 'bookmarks_owner_all'
    ) THEN
        CREATE POLICY bookmarks_owner_all ON public.bookmarks
            FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.bookmarks.bookmarks_owner_all; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Follows
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'follows'
          AND policyname = 'follows_public_read'
    ) THEN
        CREATE POLICY follows_public_read ON public.follows FOR SELECT USING (true);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.follows.follows_public_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'follows'
          AND policyname = 'follows_owner_manage'
    ) THEN
        CREATE POLICY follows_owner_manage ON public.follows
            FOR ALL USING (auth.uid() = follower_id) WITH CHECK (auth.uid() = follower_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.follows.follows_owner_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Blocked Users (Strictly Private)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'blocked_users'
          AND policyname = 'blocked_users_owner_all'
    ) THEN
        CREATE POLICY blocked_users_owner_all ON public.blocked_users
            FOR ALL USING (auth.uid() = blocker_id) WITH CHECK (auth.uid() = blocker_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.blocked_users.blocked_users_owner_all; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Article Views (Author sees aggregate/own article views; moderators/admins see all)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'article_views'
          AND policyname = 'article_views_author_read'
    ) THEN
        CREATE POLICY article_views_author_read ON public.article_views
            FOR SELECT USING (
                viewer_id = auth.uid()
                OR EXISTS (SELECT 1 FROM public.articles a WHERE a.id = article_id AND a.author_id = auth.uid())
                OR public.is_admin_or_mod(auth.uid())
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.article_views.article_views_author_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Reading History (Strictly Private)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'reading_history'
          AND policyname = 'reading_history_owner_all'
    ) THEN
        CREATE POLICY reading_history_owner_all ON public.reading_history
            FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.reading_history.reading_history_owner_all; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Publications
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publications'
          AND policyname = 'publications_public_read'
    ) THEN
        CREATE POLICY publications_public_read ON public.publications
            FOR SELECT USING (is_active = true OR owner_id = auth.uid() OR public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publications.publications_public_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publications'
          AND policyname = 'publications_owner_insert'
    ) THEN
        CREATE POLICY publications_owner_insert ON public.publications
            FOR INSERT WITH CHECK (auth.uid() = owner_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publications.publications_owner_insert; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publications'
          AND policyname = 'publications_owner_or_editor_update'
    ) THEN
        CREATE POLICY publications_owner_or_editor_update ON public.publications
            FOR UPDATE USING (
                auth.uid() = owner_id
                OR public.is_publication_member(id, auth.uid(), ARRAY['owner', 'editor']::public.publication_role[])
            )
            WITH CHECK (
                auth.uid() = owner_id
                OR public.is_publication_member(id, auth.uid(), ARRAY['owner', 'editor']::public.publication_role[])
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publications.publications_owner_or_editor_update; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publication_members'
          AND policyname = 'publication_members_read'
    ) THEN
        CREATE POLICY publication_members_read ON public.publication_members
            FOR SELECT USING (
                user_id = auth.uid()
                OR EXISTS (SELECT 1 FROM public.publications p WHERE p.id = publication_id AND p.owner_id = auth.uid())
                OR public.is_publication_member(publication_id, auth.uid(), ARRAY['owner', 'editor']::public.publication_role[])
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publication_members.publication_members_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publication_members'
          AND policyname = 'publication_members_manage'
    ) THEN
        CREATE POLICY publication_members_manage ON public.publication_members
            FOR ALL USING (
                EXISTS (SELECT 1 FROM public.publications p WHERE p.id = publication_id AND p.owner_id = auth.uid())
                OR public.is_publication_member(publication_id, auth.uid(), ARRAY['owner', 'editor']::public.publication_role[])
            )
            WITH CHECK (
                EXISTS (SELECT 1 FROM public.publications p WHERE p.id = publication_id AND p.owner_id = auth.uid())
                OR public.is_publication_member(publication_id, auth.uid(), ARRAY['owner', 'editor']::public.publication_role[])
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publication_members.publication_members_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publication_articles'
          AND policyname = 'publication_articles_read'
    ) THEN
        CREATE POLICY publication_articles_read ON public.publication_articles
            FOR SELECT USING (
                status = 'approved'
                OR submitted_by = auth.uid()
                OR public.is_publication_member(publication_id, auth.uid(), ARRAY['owner', 'editor']::public.publication_role[])
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publication_articles.publication_articles_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publication_articles'
          AND policyname = 'publication_articles_submit'
    ) THEN
        CREATE POLICY publication_articles_submit ON public.publication_articles
            FOR INSERT WITH CHECK (
                submitted_by = auth.uid()
                AND EXISTS (SELECT 1 FROM public.articles a WHERE a.id = article_id AND a.author_id = auth.uid())
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publication_articles.publication_articles_submit; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publication_articles'
          AND policyname = 'publication_articles_review'
    ) THEN
        CREATE POLICY publication_articles_review ON public.publication_articles
            FOR UPDATE USING (
                public.is_publication_member(publication_id, auth.uid(), ARRAY['owner', 'editor']::public.publication_role[])
            )
            WITH CHECK (
                public.is_publication_member(publication_id, auth.uid(), ARRAY['owner', 'editor']::public.publication_role[])
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publication_articles.publication_articles_review; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publication_followers'
          AND policyname = 'publication_followers_read'
    ) THEN
        CREATE POLICY publication_followers_read ON public.publication_followers FOR SELECT USING (true);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publication_followers.publication_followers_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'publication_followers'
          AND policyname = 'publication_followers_owner_manage'
    ) THEN
        CREATE POLICY publication_followers_owner_manage ON public.publication_followers
            FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.publication_followers.publication_followers_owner_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Subscriptions (Users read own; writes strictly restricted to server/admin)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'subscription_plans'
          AND policyname = 'subscription_plans_public_read'
    ) THEN
        CREATE POLICY subscription_plans_public_read ON public.subscription_plans FOR SELECT USING (is_active = true);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.subscription_plans.subscription_plans_public_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'subscriptions'
          AND policyname = 'subscriptions_owner_read'
    ) THEN
        CREATE POLICY subscriptions_owner_read ON public.subscriptions
            FOR SELECT USING (auth.uid() = user_id OR public.has_role(auth.uid(), 'admin'));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.subscriptions.subscriptions_owner_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'subscription_entitlements'
          AND policyname = 'subscription_entitlements_owner_read'
    ) THEN
        CREATE POLICY subscription_entitlements_owner_read ON public.subscription_entitlements
            FOR SELECT USING (auth.uid() = user_id OR public.has_role(auth.uid(), 'admin'));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.subscription_entitlements.subscription_entitlements_owner_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Videos
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'videos'
          AND policyname = 'videos_public_or_creator_read'
    ) THEN
        CREATE POLICY videos_public_or_creator_read ON public.videos
            FOR SELECT USING (status = 'published' OR creator_id = auth.uid() OR public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.videos.videos_public_or_creator_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'videos'
          AND policyname = 'videos_creator_manage'
    ) THEN
        CREATE POLICY videos_creator_manage ON public.videos
            FOR ALL USING (creator_id = auth.uid() OR public.is_admin_or_mod(auth.uid()))
            WITH CHECK (creator_id = auth.uid() OR public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.videos.videos_creator_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'video_assets'
          AND policyname = 'video_assets_read'
    ) THEN
        CREATE POLICY video_assets_read ON public.video_assets
            FOR SELECT USING (
                owner_id = auth.uid()
                OR EXISTS (SELECT 1 FROM public.videos v WHERE v.id = video_id AND v.status = 'published')
                OR public.is_admin_or_mod(auth.uid())
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.video_assets.video_assets_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'video_assets'
          AND policyname = 'video_assets_owner_manage'
    ) THEN
        CREATE POLICY video_assets_owner_manage ON public.video_assets
            FOR ALL USING (owner_id = auth.uid()) WITH CHECK (owner_id = auth.uid());
    ELSE
        RAISE NOTICE 'Preserved existing policy public.video_assets.video_assets_owner_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'video_views'
          AND policyname = 'video_views_creator_read'
    ) THEN
        CREATE POLICY video_views_creator_read ON public.video_views
            FOR SELECT USING (
                viewer_id = auth.uid()
                OR EXISTS (SELECT 1 FROM public.videos v WHERE v.id = video_id AND v.creator_id = auth.uid())
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.video_views.video_views_creator_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'video_comments'
          AND policyname = 'video_comments_read'
    ) THEN
        CREATE POLICY video_comments_read ON public.video_comments
            FOR SELECT USING (
                EXISTS (SELECT 1 FROM public.videos v WHERE v.id = video_id AND (v.status = 'published' OR v.creator_id = auth.uid()))
            );
    ELSE
        RAISE NOTICE 'Preserved existing policy public.video_comments.video_comments_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'video_comments'
          AND policyname = 'video_comments_owner_insert'
    ) THEN
        CREATE POLICY video_comments_owner_insert ON public.video_comments
            FOR INSERT WITH CHECK (auth.uid() = author_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.video_comments.video_comments_owner_insert; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'video_comments'
          AND policyname = 'video_comments_owner_delete'
    ) THEN
        CREATE POLICY video_comments_owner_delete ON public.video_comments
            FOR DELETE USING (auth.uid() = author_id OR public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.video_comments.video_comments_owner_delete; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'video_likes'
          AND policyname = 'video_likes_read'
    ) THEN
        CREATE POLICY video_likes_read ON public.video_likes FOR SELECT USING (true);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.video_likes.video_likes_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'video_likes'
          AND policyname = 'video_likes_owner_manage'
    ) THEN
        CREATE POLICY video_likes_owner_manage ON public.video_likes
            FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.video_likes.video_likes_owner_manage; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Notifications (Strictly Private)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'notifications'
          AND policyname = 'notifications_owner_read_update'
    ) THEN
        CREATE POLICY notifications_owner_read_update ON public.notifications
            FOR SELECT USING (auth.uid() = user_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.notifications.notifications_owner_read_update; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'notifications'
          AND policyname = 'notifications_owner_mark_read'
    ) THEN
        CREATE POLICY notifications_owner_mark_read ON public.notifications
            FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.notifications.notifications_owner_mark_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- AI Usage (Owner read; server inserts)
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'ai_usage'
          AND policyname = 'ai_usage_owner_read'
    ) THEN
        CREATE POLICY ai_usage_owner_read ON public.ai_usage
            FOR SELECT USING (auth.uid() = user_id OR public.has_role(auth.uid(), 'admin'));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.ai_usage.ai_usage_owner_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- Content Reports & Moderation
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'content_reports'
          AND policyname = 'content_reports_reporter_or_mod_read'
    ) THEN
        CREATE POLICY content_reports_reporter_or_mod_read ON public.content_reports
            FOR SELECT USING (auth.uid() = reporter_id OR public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.content_reports.content_reports_reporter_or_mod_read; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'content_reports'
          AND policyname = 'content_reports_auth_insert'
    ) THEN
        CREATE POLICY content_reports_auth_insert ON public.content_reports
            FOR INSERT WITH CHECK (auth.uid() = reporter_id);
    ELSE
        RAISE NOTICE 'Preserved existing policy public.content_reports.content_reports_auth_insert; verify its definition separately';
    END IF;
END;
$draftly_policy$;
DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'content_reports'
          AND policyname = 'content_reports_mod_update'
    ) THEN
        CREATE POLICY content_reports_mod_update ON public.content_reports
            FOR UPDATE USING (public.is_admin_or_mod(auth.uid()))
            WITH CHECK (public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.content_reports.content_reports_mod_update; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'moderation_actions'
          AND policyname = 'moderation_actions_mod_only'
    ) THEN
        CREATE POLICY moderation_actions_mod_only ON public.moderation_actions
            FOR ALL USING (public.is_admin_or_mod(auth.uid()))
            WITH CHECK (public.is_admin_or_mod(auth.uid()));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.moderation_actions.moderation_actions_mod_only; verify its definition separately';
    END IF;
END;
$draftly_policy$;

DO $draftly_policy$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'audit_logs'
          AND policyname = 'audit_logs_admin_only'
    ) THEN
        CREATE POLICY audit_logs_admin_only ON public.audit_logs
            FOR SELECT USING (public.has_role(auth.uid(), 'admin'));
    ELSE
        RAISE NOTICE 'Preserved existing policy public.audit_logs.audit_logs_admin_only; verify its definition separately';
    END IF;
END;
$draftly_policy$;

-- -----------------------------------------------------------------------------
-- 16. Least-Privilege Function & Table Grants
-- -----------------------------------------------------------------------------
REVOKE ALL ON FUNCTION public.publish_due_scheduled_articles() FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.publish_due_scheduled_articles() TO service_role;

REVOKE ALL ON FUNCTION public.record_article_view(uuid, uuid, text, integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.record_article_view(uuid, uuid, text, integer) TO anon, authenticated, service_role;

-- Preview ends here. Change only after schema/security review and approval.
ROLLBACK;
