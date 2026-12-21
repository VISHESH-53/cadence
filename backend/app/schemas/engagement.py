"""Activity log and notification schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class ActivityLogResponse(BaseModel):
    id: UUID
    tracker_id: UUID | None = None
    action: str
    entity_type: str
    entity_id: UUID | None = None
    summary: str
    metadata_json: dict[str, Any] | None = None
    created_at: datetime


class NotificationResponse(BaseModel):
    id: UUID
    tracker_id: UUID | None = None
    type: str
    title: str
    message: str
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    unread_count: int
    page: int
    page_size: int
    total: int
    total_pages: int


class NotificationUpdateRequest(BaseModel):
    is_read: bool
