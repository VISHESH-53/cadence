"""Tracker, category, tag, relation, and historical progress entry models."""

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

from app.core.database import Base, UTCDateTime


def utcnow() -> datetime:
    return datetime.now(UTC)


class TrackerCategory(Base):
    __tablename__ = "tracker_categories"
    __table_args__ = (
        UniqueConstraint("user_id", "slug", name="uq_tracker_categories_user_slug"),
        Index("ix_tracker_categories_user_sort", "user_id", "sort_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False)
    color: Mapped[str] = mapped_column(String(24), nullable=False, default="slate")
    description: Mapped[str | None] = mapped_column(String(240), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    trackers: Mapped[list[Tracker]] = relationship(back_populates="category")


class TrackerTag(Base):
    __tablename__ = "tracker_tags"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_tracker_tags_user_name"),
        Index("ix_tracker_tags_user", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    color: Mapped[str] = mapped_column(String(24), nullable=False, default="slate")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)

    tracker_links: Mapped[list[TrackerTagRelation]] = relationship(
        back_populates="tag", cascade="all, delete-orphan"
    )


class TrackerTagRelation(Base):
    __tablename__ = "tracker_tag_relations"

    tracker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("trackers.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tracker_tags.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    tracker: Mapped[Tracker] = relationship(back_populates="tag_links")
    tag: Mapped[TrackerTag] = relationship(back_populates="tracker_links")


class Tracker(Base):
    __tablename__ = "trackers"
    __table_args__ = (
        CheckConstraint(
            "status IN ('not_started','in_progress','paused','completed','archived')",
            name="ck_trackers_status",
        ),
        CheckConstraint(
            "priority IN ('low','medium','high','urgent')",
            name="ck_trackers_priority",
        ),
        CheckConstraint(
            "metric_unit IN ('percent','count','hours','boolean','custom')",
            name="ck_trackers_metric_unit",
        ),
        CheckConstraint("target_value > 0", name="ck_trackers_target_positive"),
        CheckConstraint("current_value >= 0", name="ck_trackers_current_nonneg"),
        CheckConstraint(
            "progress_pct >= 0 AND progress_pct <= 100",
            name="ck_trackers_progress_pct_range",
        ),
        Index("ix_trackers_user_list", "user_id", "deleted_at", "is_archived", "status"),
        Index("ix_trackers_user_due", "user_id", "deleted_at", "due_date"),
        Index("ix_trackers_user_category", "user_id", "deleted_at", "category_id"),
        Index("ix_trackers_user_priority", "user_id", "deleted_at", "priority"),
        Index("ix_trackers_reminder_scan", "due_date", "status", "is_archived", "deleted_at"),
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
    metric_unit: Mapped[str] = mapped_column(String(16), nullable=False, default="percent")
    custom_unit_label: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("100.00"))
    current_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    progress_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    archived_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    category: Mapped[TrackerCategory | None] = relationship(back_populates="trackers")
    tag_links: Mapped[list[TrackerTagRelation]] = relationship(
        back_populates="tracker", cascade="all, delete-orphan"
    )
    progress_entries: Mapped[list[ProgressEntry]] = relationship(
        back_populates="tracker", cascade="all, delete-orphan"
    )


class ProgressEntry(Base):
    __tablename__ = "progress_entries"
    __table_args__ = (
        CheckConstraint("recorded_value >= 0", name="ck_progress_entries_recorded_nonneg"),
        CheckConstraint(
            "progress_pct >= 0 AND progress_pct <= 100",
            name="ck_progress_entries_pct_range",
        ),
        Index("ix_progress_entries_user_date", "user_id", "entry_date"),
        Index("ix_progress_entries_tracker_logged", "tracker_id", "logged_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    tracker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("trackers.id", ondelete="CASCADE"), nullable=False
    )
    delta_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    recorded_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    progress_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    logged_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    tracker: Mapped[Tracker] = relationship(back_populates="progress_entries")
