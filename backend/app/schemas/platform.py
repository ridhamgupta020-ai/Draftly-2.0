"""Schemas for publications, subscriptions, videos, AI, and admin moderation."""

from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class PublicationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    slug: Optional[str] = Field(default=None, max_length=100, pattern=r"^[a-z0-9-]+$")
    tagline: str = Field(default="", max_length=180)
    description: str = Field(default="", max_length=2000)
    logo_url: Optional[str] = Field(default=None, max_length=600)
    cover_url: Optional[str] = Field(default=None, max_length=600)


class PublicationUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    tagline: Optional[str] = Field(default=None, max_length=180)
    description: Optional[str] = Field(default=None, max_length=2000)
    logo_url: Optional[str] = Field(default=None, max_length=600)
    cover_url: Optional[str] = Field(default=None, max_length=600)


class PublicationInviteRequest(BaseModel):
    user_id: UUID
    role: str = Field(default="writer", pattern=r"^(editor|writer)$")


class PublicationSubmitArticleRequest(BaseModel):
    article_id: UUID


class PublicationReviewSubmissionRequest(BaseModel):
    status: str = Field(pattern=r"^(approved|rejected)$")
    review_note: str = Field(default="", max_length=500)


class SubscriptionSubscribeRequest(BaseModel):
    plan_code: str = Field(min_length=2, max_length=64)


class VideoCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    tags: List[str] = Field(default_factory=list, max_length=10)
    thumbnail_url: Optional[str] = Field(default=None, max_length=600)
    duration_seconds: int = Field(default=0, ge=0, le=36000)
    slug: Optional[str] = Field(default=None, max_length=100, pattern=r"^[a-z0-9-]+$")


class VideoUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    tags: Optional[List[str]] = Field(default=None, max_length=10)
    thumbnail_url: Optional[str] = Field(default=None, max_length=600)
    duration_seconds: Optional[int] = Field(default=None, ge=0, le=36000)


class VideoUploadUrlRequest(BaseModel):
    filename: str = Field(min_length=3, max_length=160)
    mime_type: str = Field(pattern=r"^video/(mp4|webm|quicktime)$")
    file_size_bytes: int = Field(gt=0, le=262_144_000)


class VideoCommentRequest(BaseModel):
    body: str = Field(min_length=1, max_length=3000)
    parent_id: Optional[UUID] = None


class AIRequest(BaseModel):
    action_type: str = Field(
        pattern=r"^(ideas|titles|outline|grammar|rewrite|summarize|expand|tone|seo|tags|captions)$"
    )
    text: str = Field(min_length=1, max_length=25000)
    tone: str = Field(default="editorial", max_length=40)
    context: str = Field(default="", max_length=4000)


class ContentReportCreateRequest(BaseModel):
    target_type: str = Field(pattern=r"^(article|comment|video|video_comment|user)$")
    target_id: UUID
    reason: str = Field(min_length=3, max_length=120)
    details: str = Field(default="", max_length=1000)


class AdminRoleUpdateRequest(BaseModel):
    role: str = Field(pattern=r"^(reader|author|publication_editor|moderator|admin)$")
    action: str = Field(default="grant", pattern=r"^(grant|revoke)$")


class AdminSuspendUserRequest(BaseModel):
    is_suspended: bool
    reason: str = Field(default="", max_length=400)


class ModerationActionRequest(BaseModel):
    target_type: str = Field(pattern=r"^(article|comment|video|video_comment|user)$")
    target_id: UUID
    action: str = Field(min_length=2, max_length=80)
    reason: str = Field(default="", max_length=500)
    report_id: Optional[UUID] = None
    report_status: Optional[str] = Field(default="resolved", pattern=r"^(reviewing|resolved|dismissed)$")
