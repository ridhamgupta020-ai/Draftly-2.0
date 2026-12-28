"""Domain constants and enumerations for Draftly 2.0."""

from enum import Enum


class AppRole(str, Enum):
    READER = "reader"
    AUTHOR = "author"
    PUBLICATION_EDITOR = "publication_editor"
    MODERATOR = "moderator"
    ADMIN = "admin"


class ArticleStatus(str, Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class VideoStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class PublicationRole(str, Enum):
    OWNER = "owner"
    EDITOR = "editor"
    WRITER = "writer"
