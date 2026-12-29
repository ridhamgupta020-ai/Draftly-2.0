-- Read-only verification query for the storage bucket migration.
SELECT
    id AS bucket_name,
    public AS is_public,
    file_size_limit,
    allowed_mime_types
FROM storage.buckets
ORDER BY id;
