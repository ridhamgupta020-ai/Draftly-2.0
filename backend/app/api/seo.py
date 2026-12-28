"""Infrastructure health probes and crawler-friendly SEO endpoints."""

import html
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response

from app.core.config import Settings
from app.dependencies.auth import get_app_settings, get_supabase_client
from app.services.supabase_client import SupabaseClient

router = APIRouter(tags=["infrastructure-seo"])


@router.get("/health")
async def health_check(settings: Settings = Depends(get_app_settings)):
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
        "ai_enabled": settings.is_ai_configured,
        "payments_enabled": settings.payments_enabled,
    }


@router.get("/ready")
async def readiness_check(
    settings: Settings = Depends(get_app_settings),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    supabase_ok = await supabase.health_ping()
    return {
        "status": "ready" if supabase_ok else "degraded",
        "supabase_reachable": supabase_ok,
        "service_role_configured": settings.has_service_role,
    }


@router.get("/robots.txt", response_class=Response)
async def robots_txt(settings: Settings = Depends(get_app_settings)):
    base = settings.frontend_url.rstrip("/") if settings.frontend_url else ""
    sitemap_line = f"Sitemap: {base}/sitemap.xml\n" if base else ""
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /api/\n"
        "Disallow: /admin\n"
        "Disallow: /dashboard\n"
        "Disallow: /editor\n"
        "Disallow: /settings\n"
        f"{sitemap_line}"
    )
    return Response(content=body, media_type="text/plain")


@router.get("/sitemap.xml", response_class=Response)
async def sitemap_xml(
    settings: Settings = Depends(get_app_settings),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    base = settings.frontend_url.rstrip("/") if settings.frontend_url else "https://draftly-2-0.onrender.com"
    try:
        articles = (
            await supabase.select(
                "articles",
                columns="slug,updated_at",
                filters={"status": "eq.published"},
                order="published_at.desc",
                limit=500,
            )
            or []
        )
    except HTTPException:
        articles = []

    urls = [
        f"<url><loc>{html.escape(base)}/</loc><changefreq>daily</changefreq><priority>1.0</priority></url>",
        f"<url><loc>{html.escape(base)}/explore</loc><changefreq>daily</changefreq><priority>0.9</priority></url>",
        f"<url><loc>{html.escape(base)}/trending</loc><changefreq>daily</changefreq><priority>0.8</priority></url>",
    ]
    for art in articles:
        slug = html.escape(art["slug"])
        lastmod = html.escape((art.get("updated_at") or "")[:10])
        lastmod_tag = f"<lastmod>{lastmod}</lastmod>" if lastmod else ""
        urls.append(f"<url><loc>{html.escape(base)}/articles/{slug}</loc>{lastmod_tag}</url>")

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>"
    )
    return Response(content=xml, media_type="application/xml")


@router.get("/seo/articles/{slug}", response_class=Response)
async def prerendered_article_seo(
    slug: str,
    settings: Settings = Depends(get_app_settings),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    """Serve Open Graph, Twitter Card, Canonical, and JSON-LD metadata for social crawlers."""
    article = await supabase.select(
        "articles",
        columns="slug,title,subtitle,excerpt,seo_title,seo_description,canonical_url,cover_image_url,published_at,updated_at,author:profiles!articles_author_id_fkey(username,display_name)",
        filters={"slug": f"eq.{slug}", "status": "eq.published"},
        single=True,
    )
    if not article:
        raise HTTPException(status_code=404, detail={"code": "article_not_found", "message": "Published article not found."})

    base = settings.frontend_url.rstrip("/") if settings.frontend_url else "https://draftly-2-0.onrender.com"
    canonical = article.get("canonical_url") or f"{base}/articles/{article['slug']}"
    title = html.escape(article.get("seo_title") or article["title"])
    desc = html.escape(article.get("seo_description") or article.get("excerpt") or article.get("subtitle") or "")
    author_name = ((article.get("author") or {}).get("display_name")) or "Draftly Author"
    og_image: Optional[str] = article.get("cover_image_url")
    og_image_tag = f'<meta property="og:image" content="{html.escape(og_image)}" />' if og_image else ""

    json_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": article["title"],
            "description": article.get("seo_description") or article.get("excerpt") or "",
            "author": {"@type": "Person", "name": author_name},
            "datePublished": article.get("published_at"),
            "dateModified": article.get("updated_at"),
            "mainEntityOfPage": canonical,
        }
    )

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{title} — Draftly</title>
  <meta name="description" content="{desc}" />
  <link rel="canonical" href="{html.escape(canonical)}" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:url" content="{html.escape(canonical)}" />
  {og_image_tag}
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{title}" />
  <meta name="twitter:description" content="{desc}" />
  <script type="application/ld+json">{json_ld}</script>
</head>
<body>
  <article>
    <h1>{title}</h1>
    <p>{desc}</p>
    <p><a href="{html.escape(canonical)}">Read on Draftly</a></p>
  </article>
</body>
</html>"""
    return Response(content=page, media_type="text/html; charset=utf-8")
