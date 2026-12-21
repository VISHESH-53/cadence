"""Business logic for activity audit logging and in-app notifications."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.engagement import ActivityLog, Notification
from app.models.user import User
from app.repositories.engagement_repository import EngagementRepository
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.engagement import (
    ActivityLogResponse,
    NotificationListResponse,
    NotificationResponse,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EngagementService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = EngagementRepository(db)

    def log_activity(
        self,
        *,
        user_id: UUID,
        action: str,
        entity_type: str,
        summary: str,
        entity_id: UUID | None = None,
        tracker_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> ActivityLog:
        entry = ActivityLog(
            user_id=user_id,
            tracker_id=tracker_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            summary=summary[:280],
            metadata_json=metadata,
            ip_address=ip_address[:64] if ip_address else None,
            user_agent=user_agent[:512] if user_agent else None,
        )
        self.db.add(entry)
        self.db.flush()
        return entry

    def create_notification(
        self,
        *,
        user: User,
        type: str,
        title: str,
        message: str,
        tracker_id: UUID | None = None,
        dedupe_key: str | None = None,
    ) -> Notification | None:
        prefs = user.preferences
        if prefs is not None:
            if type == "completion" and not prefs.completion_notifications:
                return None
            if type == "status_change" and not prefs.status_change_notifications:
                return None
            if type in ("deadline_reminder", "overdue") and not prefs.deadline_reminders:
                return None
            if type == "task_reminder" and not prefs.task_reminders:
                return None
            if type == "habit_reminder" and not prefs.habit_reminders:
                return None
            if type == "goal_deadline" and not prefs.goal_deadline_alerts:
                return None
            if type == "project_milestone" and not prefs.project_milestone_alerts:
                return None
            if type == "focus_complete" and not prefs.focus_completion_notifications:
                return None

        note = Notification(
            user_id=user.id,
            tracker_id=tracker_id,
            type=type,
            title=title[:160],
            message=message,
            dedupe_key=dedupe_key,
        )
        if dedupe_key:
            try:
                with self.db.begin_nested():
                    self.db.add(note)
                    self.db.flush()
                return note
            except IntegrityError:
                return None
        self.db.add(note)
        self.db.flush()
        return note

    def list_activity(
        self,
        user_id: UUID,
        *,
        page: int = 1,
        page_size: int = 30,
        action: str | None = None,
        tracker_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> PaginatedResponse[ActivityLogResponse]:
        items, total = self.repo.list_activity(
            user_id,
            page=page,
            page_size=page_size,
            action=action,
            tracker_id=tracker_id,
            date_from=date_from,
            date_to=date_to,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return PaginatedResponse(
            items=[
                ActivityLogResponse(
                    id=i.id,
                    tracker_id=i.tracker_id,
                    action=i.action,
                    entity_type=i.entity_type,
                    entity_id=i.entity_id,
                    summary=i.summary,
                    metadata_json=i.metadata_json,
                    created_at=i.created_at,
                )
                for i in items
            ],
            meta=PaginationMeta(page=page, page_size=page_size, total=total, total_pages=total_pages),
        )

    def list_notifications(
        self,
        user_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        unread_only: bool = False,
    ) -> NotificationListResponse:
        items, total, unread_count = self.repo.list_notifications(
            user_id, page=page, page_size=page_size, unread_only=unread_only
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return NotificationListResponse(
            items=[self._to_response(n) for n in items],
            unread_count=unread_count,
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
        )

    def update_notification(self, user_id: UUID, notification_id: UUID, *, is_read: bool) -> NotificationResponse:
        note = self.repo.get_notification(user_id, notification_id)
        if note is None:
            raise NotFoundError("Notification not found.")
        note.is_read = is_read
        note.read_at = _utcnow() if is_read else None
        self.db.commit()
        self.db.refresh(note)
        return self._to_response(note)

    def mark_all_read(self, user_id: UUID) -> int:
        updated = self.repo.mark_all_read(user_id)
        self.db.commit()
        return updated

    def delete_notification(self, user_id: UUID, notification_id: UUID) -> None:
        note = self.repo.get_notification(user_id, notification_id)
        if note is None:
            raise NotFoundError("Notification not found.")
        self.db.delete(note)
        self.db.commit()

    @staticmethod
    def _to_response(n: Notification) -> NotificationResponse:
        return NotificationResponse(
            id=n.id,
            tracker_id=n.tracker_id,
            type=n.type,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            read_at=n.read_at,
            created_at=n.created_at,
        )
