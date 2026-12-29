-- Reconcile the published-article RLS rule without rewriting the applied
-- initial migration. Reapplying this correction is safe: it replaces only
-- this known policy and leaves every table, row, role, and other policy intact.
BEGIN;

DROP POLICY IF EXISTS articles_public_or_owner_read ON public.articles;

CREATE POLICY articles_public_or_owner_read ON public.articles
    FOR SELECT USING (
        (
            status = 'published'
            AND (published_at IS NULL OR published_at <= timezone('utc', now()))
            AND (
                is_premium = false
                OR public.has_active_entitlement(auth.uid(), 'premium_articles')
            )
        )
        OR author_id = auth.uid()
        OR public.is_admin_or_mod(auth.uid())
    );

COMMIT;
