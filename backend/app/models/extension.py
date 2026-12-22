"""ORM models for Chrome extension sync tokens, screen time tracking, and auto-completion rules."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime


def utcnow() -> datetime:
    return datetime.now(UTC)


class ExtensionToken(Base):
    __tablename__ = "extension_tokens"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_extension_tokens_hash"),
        Index("ix_extension_tokens_user", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False, default="Chrome Extension")
    token_prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    last_used_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class ScreenTimeEntry(Base):
    __tablename__ = "screen_time_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "entry_date", "domain", name="uq_screen_time_user_date_domain"),
        CheckConstraint("seconds_active >= 0", name="ck_screen_time_seconds_nonneg"),
        CheckConstraint(
            "category IN ('productive','neutral','distracting')",
            name="ck_screen_time_category",
        ),
        Index("ix_screen_time_user_date", "user_id", "entry_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    domain: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False, default="neutral")
    seconds_active: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class AutomationRule(Base):
    __tablename__ = "automation_rules"
    __table_args__ = (
        CheckConstraint(
            "trigger_type IN ('leetcode_accepted','video_completed','domain_minutes')",
            name="ck_automation_rules_trigger",
        ),
        CheckConstraint(
            "target_type IN ('habit','task','tracker')",
            name="ck_automation_rules_target",
        ),
        CheckConstraint("threshold_minutes >= 0", name="ck_automation_rules_threshold_nonneg"),
        CheckConstraint("increment_value > 0", name="ck_automation_rules_increment_pos"),
        Index("ix_automation_rules_user", "user_id", "enabled"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(32), nullable=False)
    domain_filter: Mapped[str | None] = mapped_column(String(160), nullable=True)
    keyword_filter: Mapped[str | None] = mapped_column(String(300), nullable=True)
    threshold_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    target_type: Mapped[str] = mapped_column(String(16), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    increment_value: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("1.00")
    )
    auto_apply: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class AutomationEvent(Base):
    __tablename__ = "automation_events"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "rule_id",
            "external_ref",
            "event_date",
            name="uq_automation_events_dedupe",
        ),
        CheckConstraint(
            "status IN ('applied','pending','undone','rejected')",
            name="ck_automation_events_status",
        ),
        Index("ix_automation_events_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    rule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("automation_rules.id", ondelete="SET NULL"), nullable=True
    )
    trigger_type: Mapped[str] = mapped_column(String(32), nullable=False)
    external_ref: Mapped[str] = mapped_column(String(200), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    applied_entity_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    applied_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    applied_progress_entry_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    previous_state_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
