"""Data access layer for activity logs and notifications."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import desc, func, select, update
from sqlalchemy.orm import Session

from app.models.engagement import ActivityLog, Notification


def _utcnow() -> datetime:
    return datetime.now(UTC)


class EngagementRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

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
    ) -> tuple[list[ActivityLog], int]:
        conditions = [ActivityLog.user_id == user_id]
        if action:
            conditions.append(ActivityLog.action == action)
        if tracker_id:
            conditions.append(ActivityLog.tracker_id == tracker_id)
        if date_from:
            conditions.append(ActivityLog.created_at >= date_from)
        if date_to:
            conditions.append(ActivityLog.created_at <= date_to)

        total = int(self.db.execute(select(func.count(ActivityLog.id)).where(*conditions)).scalar_one())
        stmt = (
            select(ActivityLog)
            .where(*conditions)
            .order_by(desc(ActivityLog.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.execute(stmt).scalars().all()), total

    def list_notifications(
        self,
        user_id: UUID,
        *,
        page: int = 1,
        page_size: int = 20,
        unread_only: bool = False,
    ) -> tuple[list[Notification], int, int]:
        conditions = [Notification.user_id == user_id]
        if unread_only:
            conditions.append(Notification.is_read.is_(False))

        total = int(
            self.db.execute(select(func.count(Notification.id)).where(*conditions)).scalar_one()
        )
        unread_count = int(
            self.db.execute(
                select(func.count(Notification.id)).where(
                    Notification.user_id == user_id,
                    Notification.is_read.is_(False),
                )
            ).scalar_one()
        )
        stmt = (
            select(Notification)
            .where(*conditions)
            .order_by(desc(Notification.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.execute(stmt).scalars().all()), total, unread_count

    def get_notification(self, user_id: UUID, notification_id: UUID) -> Notification | None:
        stmt = select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def mark_all_read(self, user_id: UUID) -> int:
        now = _utcnow()
        stmt = (
            update(Notification)
            .where(Notification.user_id == user_id, Notification.is_read.is_(False))
            .values(is_read=True, read_at=now)
        )
        result = self.db.execute(stmt)
        return int(result.rowcount or 0)
