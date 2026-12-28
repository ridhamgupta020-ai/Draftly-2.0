"""Common pagination, profile, auth, and settings Pydantic schemas."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class PaginationMeta(BaseModel):
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)
    total_returned: int = Field(ge=0)
    has_more: bool


class OnboardingRequest(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-z0-9_]{3,32}$")
    display_name: str = Field(min_length=1, max_length=80)
    bio: str = Field(default="", max_length=400)
    expertise_tags: List[str] = Field(default_factory=list, max_length=10)
    become_author: bool = True

    @field_validator("expertise_tags")
    @classmethod
    def clean_tags(cls, tags: List[str]) -> List[str]:
        return [t.strip().lower()[:32] for t in tags if t.strip()][:10]


class ProfileUpdateRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    bio: Optional[str] = Field(default=None, max_length=400)
    avatar_url: Optional[str] = Field(default=None, max_length=500)
    cover_url: Optional[str] = Field(default=None, max_length=500)
    website_url: Optional[str] = Field(default=None, max_length=300)
    location: Optional[str] = Field(default=None, max_length=100)
    expertise_tags: Optional[List[str]] = Field(default=None, max_length=10)


class UserSettingsUpdateRequest(BaseModel):
    theme_preference: Optional[str] = Field(default=None, pattern=r"^(system|light|dark)$")
    email_notifications: Optional[bool] = None
    realtime_notifications: Optional[bool] = None
    notify_new_follower: Optional[bool] = None
    notify_article_like: Optional[bool] = None
    notify_comment: Optional[bool] = None
    notify_publication: Optional[bool] = None
    show_reading_history: Optional[bool] = None
    allow_direct_mentions: Optional[bool] = None
    profile_visibility: Optional[str] = Field(default=None, pattern=r"^(public|followers|private)$")


class AccountDeleteRequest(BaseModel):
    confirm_phrase: str = Field(min_length=6, max_length=64)


class BlockUserRequest(BaseModel):
    blocked_id: UUID
    reason: str = Field(default="", max_length=300)


class AuthenticatedMeResponse(BaseModel):
    user_id: UUID
    email: Optional[str] = None
    roles: List[str]
    profile: Optional[dict] = None
    settings: Optional[dict] = None
    created_at: Optional[datetime] = None
