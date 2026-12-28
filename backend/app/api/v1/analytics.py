"""Creator analytics endpoints distinguishing measured counts from estimates."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query

from app.dependencies.auth import AuthContext, get_current_user, get_supabase_client
from app.services.supabase_client import SupabaseClient

router = APIRouter(prefix="/analytics", tags=["analytics"])

PERIOD_DAYS: Dict[str, int] = {
    "daily": 1,
    "weekly": 7,
    "monthly": 30,
    "yearly": 365,
}


@router.get("/creator")
async def creator_analytics(
    period: str = Query(default="monthly", pattern=r"^(daily|weekly|monthly|yearly)$"),
    user: AuthContext = Depends(get_current_user),
    supabase: SupabaseClient = Depends(get_supabase_client),
):
    articles: List[Dict[str, Any]] = (
        await supabase.select(
            "articles",
            columns="id,slug,title,status,views_count,likes_count,comments_count,bookmarks_count,reading_time_minutes,published_at,created_at",
            filters={"author_id": f"eq.{user.user_id}"},
            order="views_count.desc",
            user_jwt=user.raw_token,
        )
        or []
    )
    videos: List[Dict[str, Any]] = (
        await supabase.select(
            "videos",
            columns="id,slug,title,status,views_count,likes_count,comments_count",
            filters={"creator_id": f"eq.{user.user_id}"},
            user_jwt=user.raw_token,
        )
        or []
    )
    profile = await supabase.select(
        "profiles",
        columns="followers_count",
        filters={"id": f"eq.{user.user_id}"},
        user_jwt=user.raw_token,
        single=True,
    )

    cutoff = datetime.now(timezone.utc) - timedelta(days=PERIOD_DAYS[period])
    article_ids = [a["id"] for a in articles]

    unique_reader_estimate = 0
    estimated_avg_read_seconds = 0
    if article_ids:
        views = (
            await supabase.select(
                "article_views",
                columns="session_hash,read_seconds,viewed_at",
                filters={
                    "article_id": f"in.({','.join(article_ids)})",
                    "viewed_at": f"gte.{cutoff.isoformat()}",
                },
                limit=2000,
                user_jwt=user.raw_token,
            )
            or []
        )
        unique_sessions = {v["session_hash"] for v in views if v.get("session_hash")}
        unique_reader_estimate = len(unique_sessions)
        read_samples = [v["read_seconds"] for v in views if isinstance(v.get("read_seconds"), int) and v["read_seconds"] > 0]
        if read_samples:
            estimated_avg_read_seconds = int(sum(read_samples) / len(read_samples))

    total_views = sum(a.get("views_count", 0) for a in articles)
    total_likes = sum(a.get("likes_count", 0) for a in articles)
    total_comments = sum(a.get("comments_count", 0) for a in articles)
    engagement_rate = round(((total_likes + total_comments) / total_views) * 100, 2) if total_views > 0 else 0.0

    return {
        "period": period,
        "measured": {
            "total_articles": len(articles),
            "published_articles": sum(1 for a in articles if a.get("status") == "published"),
            "draft_articles": sum(1 for a in articles if a.get("status") == "draft"),
            "scheduled_articles": sum(1 for a in articles if a.get("status") == "scheduled"),
            "article_views": total_views,
            "likes": total_likes,
            "comments": total_comments,
            "followers": (profile or {}).get("followers_count", 0),
            "video_views": sum(v.get("views_count", 0) for v in videos),
            "total_videos": len(videos),
        },
        "estimates": {
            "unique_readers_in_period": unique_reader_estimate,
            "avg_read_seconds_in_period": estimated_avg_read_seconds,
            "engagement_rate_percent": engagement_rate,
            "note": "Unique readers and reading durations are deduplicated session estimates.",
        },
        "top_articles": articles[:5],
    }
