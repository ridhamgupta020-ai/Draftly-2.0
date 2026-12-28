# Draftly 2.0 Storage Architecture

| Bucket | Visibility | Max Size | Allowed MIME Types | Path Convention |
| --- | --- | --- | --- | --- |
| `avatars` | Public | 5 MB | JPEG, PNG, WebP, AVIF | `<user_id>/<filename>` |
| `publication-logos` | Public | 5 MB | JPEG, PNG, WebP, SVG | `<user_id>/<pub_id>/<filename>` |
| `article-covers` | Public | 10 MB | JPEG, PNG, WebP, AVIF | `<user_id>/<article_id>/<filename>` |
| `article-media` | Public (published) | 15 MB | JPEG, PNG, WebP, GIF, AVIF | `<user_id>/<article_id>/<filename>` |
| `private-draft-media` | Private (Signed URL) | 15 MB | JPEG, PNG, WebP, GIF, PDF | `<user_id>/<draft_id>/<filename>` |
| `videos` | Private (Signed URL) | 250 MB | MP4, WebM, MOV | `<user_id>/<video_id>/<filename>` |
| `video-thumbnails` | Public | 5 MB | JPEG, PNG, WebP | `<user_id>/<video_id>/<filename>` |
| `private-creator-assets` | Private (Signed URL) | 50 MB | Images, PDF, Text, Markdown | `<user_id>/<asset_id>/<filename>` |

## Security Guarantees
- First path segment MUST match `auth.uid()::text`, enforced by PostgreSQL Storage RLS.
- Private draft media (`private-draft-media`) and raw video objects (`videos`) require short-lived signed URLs issued after authorization checks.
- Orphaned files are audited by the `media-cleanup` Edge Function.
