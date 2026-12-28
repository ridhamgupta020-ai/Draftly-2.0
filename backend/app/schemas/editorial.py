"""Editorial, article, comment, bookmark, and search Pydantic schemas."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ArticleCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=220)
    subtitle: str = Field(default="", max_length=300)
    excerpt: str = Field(default="", max_length=500)
    content_markdown: str = Field(default="", max_length=250_000)
    content_html: str = Field(default="", max_length=350_000)
    cover_image_url: Optional[str] = Field(default=None, max_length=600)
    category_id: Optional[UUID] = None
    tags: List[str] = Field(default_factory=list, max_length=8)
    slug: Optional[str] = Field(default=None, max_length=110, pattern=r"^[a-z0-9-]+$")
    seo_title: Optional[str] = Field(default=None, max_length=120)
    seo_description: Optional[str] = Field(default=None, max_length=200)
    canonical_url: Optional[str] = Field(default=None, max_length=500)
    is_premium: bool = False


class ArticleUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=220)
    subtitle: Optional[str] = Field(default=None, max_length=300)
    excerpt: Optional[str] = Field(default=None, max_length=500)
    content_markdown: Optional[str] = Field(default=None, max_length=250_000)
    content_html: Optional[str] = Field(default=None, max_length=350_000)
    cover_image_url: Optional[str] = Field(default=None, max_length=600)
    category_id: Optional[UUID] = None
    tags: Optional[List[str]] = Field(default=None, max_length=8)
    slug: Optional[str] = Field(default=None, max_length=110, pattern=r"^[a-z0-9-]+$")
    seo_title: Optional[str] = Field(default=None, max_length=120)
    seo_description: Optional[str] = Field(default=None, max_length=200)
    canonical_url: Optional[str] = Field(default=None, max_length=500)
    is_premium: Optional[bool] = None
    expected_updated_at: Optional[datetime] = None
    save_version: bool = False
    change_summary: str = Field(default="Editor update", max_length=160)


class ArticleScheduleRequest(BaseModel):
    scheduled_at: datetime


class ArticleViewTrackRequest(BaseModel):
    session_hash: str = Field(min_length=8, max_length=128)
    read_seconds: int = Field(default=0, ge=0, le=36000)
    progress_percent: int = Field(default=0, ge=0, le=100)


class CommentCreateRequest(BaseModel):
    article_id: UUID
    body: str = Field(min_length=1, max_length=5000)
    parent_id: Optional[UUID] = None


class CommentUpdateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=5000)


class BookmarkRequest(BaseModel):
    article_id: UUID
    note: str = Field(default="", max_length=500)
