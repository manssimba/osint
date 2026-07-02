from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SourceType = Literal["rss", "telegram_web", "telegram_mtproto"]


class ConflictCreate(BaseModel):
    slug: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None


class ConflictOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    description: str | None
    created_at: datetime


class SourceCreate(BaseModel):
    conflict_id: int
    type: SourceType
    identifier: str = Field(min_length=1, max_length=500)
    name: str | None = Field(default=None, max_length=200)
    enabled: bool = True
    poll_interval_seconds: int = Field(default=300, ge=30, le=86400)


class SourceUpdate(BaseModel):
    conflict_id: int | None = None
    name: str | None = Field(default=None, max_length=200)
    enabled: bool | None = None
    poll_interval_seconds: int | None = Field(default=None, ge=30, le=86400)


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conflict_id: int
    type: SourceType
    identifier: str
    name: str
    enabled: bool
    poll_interval_seconds: int
    last_polled_at: datetime | None
    last_error: str | None
    last_error_at: datetime | None
    created_at: datetime
    item_count: int = 0


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_id: int
    source_name: str
    source_type: SourceType
    conflict_id: int
    external_id: str
    url: str | None
    author: str | None
    published_at: datetime | None
    fetched_at: datetime
    original_text: str
    original_lang: str | None
    translated_text: str | None
    translation_status: str
    media: list


class ItemPage(BaseModel):
    items: list[ItemOut]
    next_cursor: int | None


class StatsOut(BaseModel):
    total_items: int
    items_last_24h: int
    active_sources: int
    pending_translations: int
    failed_translations: int
    by_source: list[dict]
