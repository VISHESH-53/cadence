"""Calendar events and recurrence rule models."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, PortableJSON, UTCDateTime


def utcnow() -> datetime:
    return datetime.now(UTC)


class CalendarRecurrenceRule(Base):
    __tablename__ = "calendar_recurrence_rules"
    __table_args__ = (
        CheckConstraint(
            "frequency IN ('daily','weekdays','weekly','monthly','yearly')",
            name="ck_calendar_rrule_frequency",
        ),
        CheckConstraint("interval >= 1", name="ck_calendar_rrule_interval_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    interval: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    by_weekdays_json: Mapped[list[int] | None] = mapped_column(PortableJSON, nullable=True)
    until_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    count_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    exception_dates_json: Mapped[list[str] | None] = mapped_column(PortableJSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class CalendarEvent(Base):
    __tablename__ = "calendar_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('event','focus','milestone','deadline','habit')",
            name="ck_calendar_events_type",
        ),
        Index("ix_calendar_events_user_window", "user_id", "deleted_at", "start_at", "end_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    recurrence_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("calendar_recurrence_rules.id", ondelete="SET NULL"), nullable=True
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    goal_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("goals.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False, default="event")
    color: Mapped[str] = mapped_column(String(24), nullable=False, default="blue")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    start_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    end_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    all_day: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reminder_minutes_before: Mapped[int | None] = mapped_column(Integer, nullable=True)
    external_source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    recurrence_rule: Mapped[CalendarRecurrenceRule | None] = relationship()
