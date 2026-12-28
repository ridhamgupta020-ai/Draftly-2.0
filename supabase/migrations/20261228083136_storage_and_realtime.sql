
BEGIN;

-- 1. Storage buckets

INSERT INTO storage.buckets
    (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    ('avatars', 'avatars', true, 5242880,
        ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/avif']),

    ('publication-logos', 'publication-logos', true, 5242880,
        ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/svg+xml']),

    ('article-covers', 'article-covers', true, 10485760,
        ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/avif']),

    ('article-media', 'article-media', true, 15728640,
        ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif', 'image/avif']),

    ('private-draft-media', 'private-draft-media', false, 15728640,
        ARRAY['image/jpeg', 'image/png', 'image/webp', 'image/gif', 'application/pdf']),

    ('videos', 'videos', false, 262144000,
        ARRAY['video/mp4', 'video/webm', 'video/quicktime']),

    ('video-thumbnails', 'video-thumbnails', true, 5242880,
        ARRAY['image/jpeg', 'image/png', 'image/webp']),

    ('private-creator-assets', 'private-creator-assets', false, 52428800,
        ARRAY['image/jpeg', 'image/png', 'image/webp', 'application/pdf', 'text/plain', 'text/markdown'])

ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;


-- 2. Remove duplicate Draftly storage policies

DROP POLICY IF EXISTS storage_public_read_assets
ON storage.objects;

DROP POLICY IF EXISTS storage_owner_insert_public_assets
ON storage.objects;

DROP POLICY IF EXISTS storage_owner_update_public_assets
ON storage.objects;

DROP POLICY IF EXISTS storage_owner_delete_public_assets
ON storage.objects;

DROP POLICY IF EXISTS storage_private_owner_read
ON storage.objects;

DROP POLICY IF EXISTS storage_private_owner_insert
ON storage.objects;

DROP POLICY IF EXISTS storage_private_owner_update
ON storage.objects;

DROP POLICY IF EXISTS storage_private_owner_delete
ON storage.objects;


-- 3. Public read access

CREATE POLICY storage_public_read_assets
ON storage.objects
FOR SELECT
USING (
    bucket_id IN (
        'avatars',
        'publication-logos',
        'article-covers',
        'article-media',
        'video-thumbnails'
    )
);


-- 4. Public assets: owner upload

CREATE POLICY storage_owner_insert_public_assets
ON storage.objects
FOR INSERT TO authenticated
WITH CHECK (
    bucket_id IN (
        'avatars',
        'publication-logos',
        'article-covers',
        'article-media',
        'video-thumbnails'
    )
    AND (storage.foldername(name))[1] = auth.uid()::text
);


-- 5. Public assets: owner update

CREATE POLICY storage_owner_update_public_assets
ON storage.objects
FOR UPDATE TO authenticated
USING (
    bucket_id IN (
        'avatars',
        'publication-logos',
        'article-covers',
        'article-media',
        'video-thumbnails'
    )
    AND (storage.foldername(name))[1] = auth.uid()::text
)
WITH CHECK (
    bucket_id IN (
        'avatars',
        'publication-logos',
        'article-covers',
        'article-media',
        'video-thumbnails'
    )
    AND (storage.foldername(name))[1] = auth.uid()::text
);


-- 6. Public assets: owner delete

CREATE POLICY storage_owner_delete_public_assets
ON storage.objects
FOR DELETE TO authenticated
USING (
    bucket_id IN (
        'avatars',
        'publication-logos',
        'article-covers',
        'article-media',
        'video-thumbnails'
    )
    AND (storage.foldername(name))[1] = auth.uid()::text
);


-- 7. Private assets: authorized read

CREATE POLICY storage_private_owner_read
ON storage.objects
FOR SELECT TO authenticated
USING (
    bucket_id IN (
        'private-draft-media',
        'private-creator-assets',
        'videos'
    )
    AND (
        (storage.foldername(name))[1] = auth.uid()::text
        OR public.is_admin_or_mod(auth.uid())
    )
);


-- 8. Private assets: owner upload

CREATE POLICY storage_private_owner_insert
ON storage.objects
FOR INSERT TO authenticated
WITH CHECK (
    bucket_id IN (
        'private-draft-media',
        'private-creator-assets',
        'videos'
    )
    AND (storage.foldername(name))[1] = auth.uid()::text
);


-- 9. Private assets: owner update

CREATE POLICY storage_private_owner_update
ON storage.objects
FOR UPDATE TO authenticated
USING (
    bucket_id IN (
        'private-draft-media',
        'private-creator-assets',
        'videos'
    )
    AND (storage.foldername(name))[1] = auth.uid()::text
)
WITH CHECK (
    bucket_id IN (
        'private-draft-media',
        'private-creator-assets',
        'videos'
    )
    AND (storage.foldername(name))[1] = auth.uid()::text
);


-- 10. Private assets: owner delete

CREATE POLICY storage_private_owner_delete
ON storage.objects
FOR DELETE TO authenticated
USING (
    bucket_id IN (
        'private-draft-media',
        'private-creator-assets',
        'videos'
    )
    AND (storage.foldername(name))[1] = auth.uid()::text
);


-- 11. Enable Realtime notifications

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_publication_tables
        WHERE pubname = 'supabase_realtime'
          AND schemaname = 'public'
          AND tablename = 'notifications'
    ) THEN
        ALTER PUBLICATION supabase_realtime
        ADD TABLE public.notifications;
    END IF;
EXCEPTION
    WHEN undefined_object THEN
        NULL;
END $$;

COMMIT;


-- 12. Verify storage buckets

SELECT
    id AS bucket_name,
    public AS is_public,
    file_size_limit,
    allowed_mime_types
FROM storage.buckets
ORDER BY id;
