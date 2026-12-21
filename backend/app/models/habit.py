"""Habit and historical habit completion log models."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, PortableJSON, UTCDateTime


def utcnow() -> datetime:
    return datetime.now(UTC)


class Habit(Base):
    __tablename__ = "habits"
    __table_args__ = (
        CheckConstraint(
            "tracking_type IN ('boolean','numeric','duration')",
            name="ck_habits_tracking_type",
        ),
        CheckConstraint(
            "frequency_type IN ('daily','weekdays','weekly_days','custom_interval')",
            name="ck_habits_frequency_type",
        ),
        CheckConstraint("target_value > 0", name="ck_habits_target_positive"),
        CheckConstraint("interval_days >= 1", name="ck_habits_interval_positive"),
        Index("ix_habits_user_active", "user_id", "deleted_at", "is_paused"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    color: Mapped[str] = mapped_column(String(24), nullable=False, default="emerald")
    tracking_type: Mapped[str] = mapped_column(String(16), nullable=False, default="boolean")
    target_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("1.00"))
    unit_label: Mapped[str | None] = mapped_column(String(24), nullable=True)
    frequency_type: Mapped[str] = mapped_column(String(20), nullable=False, default="daily")
    interval_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    target_weekdays_json: Mapped[list[int] | None] = mapped_column(PortableJSON, nullable=True)
    rest_weekdays_json: Mapped[list[int] | None] = mapped_column(PortableJSON, nullable=True)
    reminder_time: Mapped[str | None] = mapped_column(String(5), nullable=True)  # HH:MM local
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    paused_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    logs: Mapped[list[HabitLog]] = relationship(
        back_populates="habit", cascade="all, delete-orphan"
    )


class HabitLog(Base):
    __tablename__ = "habit_logs"
    __table_args__ = (
        UniqueConstraint("habit_id", "log_date", name="uq_habit_logs_habit_date"),
        CheckConstraint("value >= 0", name="ck_habit_logs_value_nonneg"),
        Index("ix_habit_logs_user_date", "user_id", "log_date"),
        Index("ix_habit_logs_habit_date", "habit_id", "log_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    habit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("habits.id", ondelete="CASCADE"), nullable=False
    )
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("1.00"))
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_freeze: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    logged_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    habit: Mapped[Habit] = relationship(back_populates="logs")
