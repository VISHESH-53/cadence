"""ORM models for AI LifeOS: profile, memories, conversations, plans, travel, reviews, usage."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, PortableJSON, UTCDateTime


def utcnow() -> datetime:
    return datetime.now(UTC)


class AIProfile(Base):
    __tablename__ = "ai_profiles"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_ai_profiles_user"),
        CheckConstraint(
            "onboarding_step >= 0 AND onboarding_step <= 6",
            name="ck_ai_profiles_onboarding_step",
        ),
        CheckConstraint(
            "weekly_plan_day >= 0 AND weekly_plan_day <= 6",
            name="ck_ai_profiles_weekly_plan_day",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    ai_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    onboarding_step: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    profile_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    personal_profile_json: Mapped[dict[str, Any]] = mapped_column(
        PortableJSON, nullable=False, default=dict
    )
    routine_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    planning_preferences_json: Mapped[dict[str, Any]] = mapped_column(
        PortableJSON, nullable=False, default=dict
    )
    travel_preferences_json: Mapped[dict[str, Any]] = mapped_column(
        PortableJSON, nullable=False, default=dict
    )
    responsibilities_json: Mapped[dict[str, Any]] = mapped_column(
        PortableJSON, nullable=False, default=dict
    )
    auto_morning_briefing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    morning_briefing_time: Mapped[str] = mapped_column(String(5), nullable=False, default="07:30")
    auto_evening_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    evening_review_time: Mapped[str] = mapped_column(String(5), nullable=False, default="21:00")
    auto_weekly_plan: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    weekly_plan_day: Mapped[int] = mapped_column(Integer, nullable=False, default=6)  # Sunday
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class AIMemory(Base):
    __tablename__ = "ai_memories"
    __table_args__ = (
        UniqueConstraint("user_id", "category", "memory_key", name="uq_ai_memories_user_cat_key"),
        CheckConstraint(
            "category IN ('personal_profile','long_term_goal','short_term_goal','daily_routine',"
            "'weekly_schedule','productivity_preference','commitment','travel_preference',"
            "'work_study_preference','ongoing_project','planning_history','learned_preference')",
            name="ck_ai_memories_category",
        ),
        CheckConstraint(
            "source IN ('onboarding','user_explicit','chat_inferred','evening_review','manual','app_sync')",
            name="ck_ai_memories_source",
        ),
        CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="ck_ai_memories_confidence"),
        Index("ix_ai_memories_user_category", "user_id", "category", "is_user_confirmed"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    memory_key: Mapped[str] = mapped_column(String(120), nullable=False)
    memory_value: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    source: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    is_user_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class AIConversation(Base):
    __tablename__ = "ai_conversations"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('assistant','onboarding','review')",
            name="ck_ai_conversations_purpose",
        ),
        Index("ix_ai_conversations_user_updated", "user_id", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False, default="New conversation")
    purpose: Mapped[str] = mapped_column(String(20), nullable=False, default="assistant")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    messages: Mapped[list[AIMessage]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="AIMessage.created_at"
    )


class AIMessage(Base):
    __tablename__ = "ai_messages"
    __table_args__ = (
        CheckConstraint(
            "role IN ('user','assistant','system','tool')",
            name="ck_ai_messages_role",
        ),
        Index("ix_ai_messages_conv_created", "conversation_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(PortableJSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)

    conversation: Mapped[AIConversation] = relationship(back_populates="messages")


class UserSavedLocation(Base):
    __tablename__ = "user_saved_locations"
    __table_args__ = (
        CheckConstraint(
            "location_type IN ('home','college','office','gym','frequent','other')",
            name="ck_user_saved_locations_type",
        ),
        Index("ix_user_saved_locations_user", "user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    location_type: Mapped[str] = mapped_column(String(24), nullable=False, default="other")
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    location_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    encrypted_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_commute_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    preferred_mode: Mapped[str | None] = mapped_column(String(24), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class UserTravelPlan(Base):
    __tablename__ = "user_travel_plans"
    __table_args__ = (
        CheckConstraint(
            "transport_mode IN ('drive','transit','train','flight','walk','bike','other')",
            name="ck_user_travel_plans_mode",
        ),
        CheckConstraint(
            "duration_source IN ('google_maps','user_provided','estimate_unknown')",
            name="ck_user_travel_plans_duration_src",
        ),
        CheckConstraint(
            "travel_status IN ('planned','active','completed','cancelled')",
            name="ck_user_travel_plans_status",
        ),
        Index("ix_user_travel_plans_user_departure", "user_id", "departure_time"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    origin: Mapped[str | None] = mapped_column(String(200), nullable=True)
    destination: Mapped[str] = mapped_column(String(200), nullable=False)
    departure_time: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    arrival_time: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    return_time: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    transport_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="other")
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration_source: Mapped[str] = mapped_column(
        String(24), nullable=False, default="estimate_unknown"
    )
    travel_status: Mapped[str] = mapped_column(String(20), nullable=False, default="planned")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    linked_event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("calendar_events.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )


class AIDailyPlan(Base):
    __tablename__ = "ai_daily_plans"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','proposed','approved','superseded')",
            name="ck_ai_daily_plans_status",
        ),
        CheckConstraint(
            "generated_by IN ('hybrid_llm','deterministic')",
            name="ck_ai_daily_plans_generated_by",
        ),
        Index("ix_ai_daily_plans_user_date_status", "user_id", "plan_date", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    plan_date: Mapped[date] = mapped_column(Date, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="proposed")
    generated_by: Mapped[str] = mapped_column(String(24), nullable=False, default="deterministic")
    plan_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    briefing_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    validation_warnings_json: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON, nullable=False, default=list
    )
    context_snapshot_json: Mapped[dict[str, Any]] = mapped_column(
        PortableJSON, nullable=False, default=dict
    )
    generated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    blocks: Mapped[list[AIScheduleBlock]] = relationship(
        back_populates="daily_plan",
        cascade="all, delete-orphan",
        order_by="AIScheduleBlock.start_time, AIScheduleBlock.sort_order",
    )


class AIScheduleBlock(Base):
    __tablename__ = "ai_schedule_blocks"
    __table_args__ = (
        CheckConstraint(
            "activity_type IN ('routine','meal','fixed_event','travel','task','deep_work',"
            "'habit','goal','break','buffer','review','free')",
            name="ck_ai_schedule_blocks_type",
        ),
        CheckConstraint(
            "priority IN ('low','medium','high','urgent')",
            name="ck_ai_schedule_blocks_priority",
        ),
        CheckConstraint(
            "status IN ('planned','completed','skipped','moved')",
            name="ck_ai_schedule_blocks_status",
        ),
        Index("ix_ai_schedule_blocks_plan_time", "daily_plan_id", "start_time"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    daily_plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("ai_daily_plans.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("calendar_events.id", ondelete="SET NULL"), nullable=True
    )
    habit_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("habits.id", ondelete="SET NULL"), nullable=True
    )
    goal_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("goals.id", ondelete="SET NULL"), nullable=True
    )
    travel_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("user_travel_plans.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_time: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    activity_type: Mapped[str] = mapped_column(String(24), nullable=False, default="task")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="planned")
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    daily_plan: Mapped[AIDailyPlan] = relationship(back_populates="blocks")


class AIPlanChange(Base):
    __tablename__ = "ai_plan_changes"
    __table_args__ = (Index("ix_ai_plan_changes_user_created", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    original_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_daily_plans.id", ondelete="SET NULL"), nullable=True
    )
    revised_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("ai_daily_plans.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    change_summary_json: Mapped[dict[str, Any]] = mapped_column(
        PortableJSON, nullable=False, default=dict
    )
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class AIReview(Base):
    __tablename__ = "ai_reviews"
    __table_args__ = (
        CheckConstraint(
            "review_type IN ('daily_briefing','evening_review','weekly_plan','weekly_review')",
            name="ck_ai_reviews_type",
        ),
        Index("ix_ai_reviews_user_type_period", "user_id", "review_type", "period_start"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    review_type: Mapped[str] = mapped_column(String(24), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    ai_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="deterministic")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)


class AIUsageLog(Base):
    __tablename__ = "ai_usage_logs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('ok','fallback','error')",
            name="ck_ai_usage_logs_status",
        ),
        Index("ix_ai_usage_logs_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    feature: Mapped[str] = mapped_column(String(32), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ok")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utcnow)
