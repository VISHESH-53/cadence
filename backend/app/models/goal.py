"""Goal, milestone, progress history, and goal-to-task / goal-to-habit link models."""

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
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, UTCDateTime


def utcnow() -> datetime:
    return datetime.now(UTC)


class Goal(Base):
    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('not_started','in_progress','paused','completed','archived')",
            name="ck_goals_status",
        ),
        CheckConstraint("priority IN ('low','medium','high','urgent')", name="ck_goals_priority"),
        CheckConstraint("target_value > 0", name="ck_goals_target_positive"),
        CheckConstraint("current_value >= 0", name="ck_goals_current_nonneg"),
        CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="ck_goals_pct_range"),
        Index("ix_goals_user_status", "user_id", "deleted_at", "status"),
        Index("ix_goals_user_due", "user_id", "deleted_at", "due_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("tracker_categories.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_started")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    unit_label: Mapped[str] = mapped_column(String(24), nullable=False, default="%")
    target_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("100.00"))
    current_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    progress_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    milestones: Mapped[list[GoalMilestone]] = relationship(
        back_populates="goal", cascade="all, delete-orphan", order_by="GoalMilestone.sort_order"
    )
    progress_entries: Mapped[list[GoalProgressEntry]] = relationship(
        back_populates="goal", cascade="all, delete-orphan"
    )
    task_links: Mapped[list[GoalTaskLink]] = relationship(
        back_populates="goal", cascade="all, delete-orphan"
    )
    habit_links: Mapped[list[GoalHabitLink]] = relationship(
        back_populates="goal", cascade="all, delete-orphan"
    )


class GoalMilestone(Base):
    __tablename__ = "goal_milestones"
    __table_args__ = (Index("ix_goal_milestones_goal", "goal_id", "sort_order"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("goals.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    due_date: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    goal: Mapped[Goal] = relationship(back_populates="milestones")


class GoalProgressEntry(Base):
    __tablename__ = "goal_progress_entries"
    __table_args__ = (Index("ix_goal_progress_goal_logged", "goal_id", "logged_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    goal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("goals.id", ondelete="CASCADE"), nullable=False
    )
    delta_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    recorded_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    progress_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    logged_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    goal: Mapped[Goal] = relationship(back_populates="progress_entries")


class GoalTaskLink(Base):
    __tablename__ = "goal_task_links"

    goal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("goals.id", ondelete="CASCADE"), primary_key=True
    )
    task_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    goal: Mapped[Goal] = relationship(back_populates="task_links")


class GoalHabitLink(Base):
    __tablename__ = "goal_habit_links"

    goal_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("goals.id", ondelete="CASCADE"), primary_key=True
    )
    habit_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("habits.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    goal: Mapped[Goal] = relationship(back_populates="habit_links")
