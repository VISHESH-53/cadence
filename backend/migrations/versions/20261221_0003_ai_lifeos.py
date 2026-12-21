"""Add AI LifeOS tables: profile, memories, conversations, plans, schedule blocks, travel, reviews, usage.

Revision ID: 20261221_0003
Revises: 20261219_0002
Create Date: 2026-12-21 14:00:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261221_0003"
down_revision: Union[str, None] = "20261219_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type() -> sa.types.TypeEngine:
    return postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    # 1. Expand notifications type CHECK constraint cleanly
    new_check = (
        "type IN ('deadline_reminder','overdue','status_change','completion','security','system',"
        "'task_reminder','habit_reminder','goal_deadline','project_milestone','focus_complete',"
        "'ai_briefing','ai_evening_review','ai_weekly_plan','ai_plan_proposal')"
    )
    if is_sqlite:
        with op.batch_alter_table("notifications") as batch_op:
            batch_op.drop_constraint("ck_notifications_type", type_="check")
            batch_op.create_check_constraint("ck_notifications_type", new_check)
    else:
        op.drop_constraint("ck_notifications_type", "notifications", type_="check")
        op.create_check_constraint("ck_notifications_type", "notifications", new_check)

    # 2. ai_profiles
    op.create_table(
        "ai_profiles",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ai_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("onboarding_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("onboarding_step", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("profile_summary", sa.Text(), nullable=True),
        sa.Column("personal_profile_json", _json_type(), nullable=False),
        sa.Column("routine_json", _json_type(), nullable=False),
        sa.Column("planning_preferences_json", _json_type(), nullable=False),
        sa.Column("travel_preferences_json", _json_type(), nullable=False),
        sa.Column("responsibilities_json", _json_type(), nullable=False),
        sa.Column("auto_morning_briefing", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("morning_briefing_time", sa.String(length=5), nullable=False, server_default="07:30"),
        sa.Column("auto_evening_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("evening_review_time", sa.String(length=5), nullable=False, server_default="21:00"),
        sa.Column("auto_weekly_plan", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("weekly_plan_day", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", name="uq_ai_profiles_user"),
        sa.CheckConstraint("onboarding_step >= 0 AND onboarding_step <= 6", name="ck_ai_profiles_onboarding_step"),
        sa.CheckConstraint("weekly_plan_day >= 0 AND weekly_plan_day <= 6", name="ck_ai_profiles_weekly_plan_day"),
    )

    # 3. ai_memories
    op.create_table(
        "ai_memories",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("memory_key", sa.String(length=120), nullable=False),
        sa.Column("memory_value", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("source", sa.String(length=24), nullable=False, server_default="manual"),
        sa.Column("is_user_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "category", "memory_key", name="uq_ai_memories_user_cat_key"),
        sa.CheckConstraint(
            "category IN ('personal_profile','long_term_goal','short_term_goal','daily_routine',"
            "'weekly_schedule','productivity_preference','commitment','travel_preference',"
            "'work_study_preference','ongoing_project','planning_history','learned_preference')",
            name="ck_ai_memories_category",
        ),
        sa.CheckConstraint(
            "source IN ('onboarding','user_explicit','chat_inferred','evening_review','manual','app_sync')",
            name="ck_ai_memories_source",
        ),
        sa.CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="ck_ai_memories_confidence"),
    )
    op.create_index("ix_ai_memories_user_category", "ai_memories", ["user_id", "category", "is_user_confirmed"])

    # 4. ai_conversations
    op.create_table(
        "ai_conversations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False, server_default="New conversation"),
        sa.Column("purpose", sa.String(length=20), nullable=False, server_default="assistant"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("purpose IN ('assistant','onboarding','review')", name="ck_ai_conversations_purpose"),
    )
    op.create_index("ix_ai_conversations_user_updated", "ai_conversations", ["user_id", "updated_at"])

    # 5. ai_messages
    op.create_table(
        "ai_messages",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("conversation_id", sa.Uuid(), sa.ForeignKey("ai_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("metadata_json", _json_type(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('user','assistant','system','tool')", name="ck_ai_messages_role"),
    )
    op.create_index("ix_ai_messages_conv_created", "ai_messages", ["conversation_id", "created_at"])

    # 6. user_saved_locations
    op.create_table(
        "user_saved_locations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("location_type", sa.String(length=24), nullable=False, server_default="other"),
        sa.Column("city", sa.String(length=100), nullable=True),
        sa.Column("location_reference", sa.String(length=200), nullable=True),
        sa.Column("encrypted_address", sa.Text(), nullable=True),
        sa.Column("default_commute_minutes", sa.Integer(), nullable=True),
        sa.Column("preferred_mode", sa.String(length=24), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "location_type IN ('home','college','office','gym','frequent','other')",
            name="ck_user_saved_locations_type",
        ),
    )
    op.create_index("ix_user_saved_locations_user", "user_saved_locations", ["user_id"])

    # 7. user_travel_plans
    op.create_table(
        "user_travel_plans",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("origin", sa.String(length=200), nullable=True),
        sa.Column("destination", sa.String(length=200), nullable=False),
        sa.Column("departure_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("arrival_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("return_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("transport_mode", sa.String(length=20), nullable=False, server_default="other"),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("duration_source", sa.String(length=24), nullable=False, server_default="estimate_unknown"),
        sa.Column("travel_status", sa.String(length=20), nullable=False, server_default="planned"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("linked_event_id", sa.Uuid(), sa.ForeignKey("calendar_events.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "transport_mode IN ('drive','transit','train','flight','walk','bike','other')",
            name="ck_user_travel_plans_mode",
        ),
        sa.CheckConstraint(
            "duration_source IN ('google_maps','user_provided','estimate_unknown')",
            name="ck_user_travel_plans_duration_src",
        ),
        sa.CheckConstraint(
            "travel_status IN ('planned','active','completed','cancelled')",
            name="ck_user_travel_plans_status",
        ),
    )
    op.create_index("ix_user_travel_plans_user_departure", "user_travel_plans", ["user_id", "departure_time"])

    # 8. ai_daily_plans
    op.create_table(
        "ai_daily_plans",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_date", sa.Date(), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="proposed"),
        sa.Column("generated_by", sa.String(length=24), nullable=False, server_default="deterministic"),
        sa.Column("plan_summary", sa.Text(), nullable=True),
        sa.Column("briefing_text", sa.Text(), nullable=True),
        sa.Column("validation_warnings_json", _json_type(), nullable=False),
        sa.Column("context_snapshot_json", _json_type(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('draft','proposed','approved','superseded')", name="ck_ai_daily_plans_status"),
        sa.CheckConstraint("generated_by IN ('hybrid_llm','deterministic')", name="ck_ai_daily_plans_generated_by"),
    )
    op.create_index("ix_ai_daily_plans_user_date_status", "ai_daily_plans", ["user_id", "plan_date", "status"])

    # 9. ai_schedule_blocks
    op.create_table(
        "ai_schedule_blocks",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("daily_plan_id", sa.Uuid(), sa.ForeignKey("ai_daily_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_id", sa.Uuid(), sa.ForeignKey("calendar_events.id", ondelete="SET NULL"), nullable=True),
        sa.Column("habit_id", sa.Uuid(), sa.ForeignKey("habits.id", ondelete="SET NULL"), nullable=True),
        sa.Column("goal_id", sa.Uuid(), sa.ForeignKey("goals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("travel_plan_id", sa.Uuid(), sa.ForeignKey("user_travel_plans.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activity_type", sa.String(length=24), nullable=False, server_default="task"),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="planned"),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint(
            "activity_type IN ('routine','meal','fixed_event','travel','task','deep_work',"
            "'habit','goal','break','buffer','review','free')",
            name="ck_ai_schedule_blocks_type",
        ),
        sa.CheckConstraint("priority IN ('low','medium','high','urgent')", name="ck_ai_schedule_blocks_priority"),
        sa.CheckConstraint("status IN ('planned','completed','skipped','moved')", name="ck_ai_schedule_blocks_status"),
    )
    op.create_index("ix_ai_schedule_blocks_plan_time", "ai_schedule_blocks", ["daily_plan_id", "start_time"])

    # 10. ai_plan_changes
    op.create_table(
        "ai_plan_changes",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_plan_id", sa.Uuid(), sa.ForeignKey("ai_daily_plans.id", ondelete="SET NULL"), nullable=True),
        sa.Column("revised_plan_id", sa.Uuid(), sa.ForeignKey("ai_daily_plans.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("change_summary_json", _json_type(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_plan_changes_user_created", "ai_plan_changes", ["user_id", "created_at"])

    # 11. ai_reviews
    op.create_table(
        "ai_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_type", sa.String(length=24), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("payload_json", _json_type(), nullable=False),
        sa.Column("ai_mode", sa.String(length=24), nullable=False, server_default="deterministic"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "review_type IN ('daily_briefing','evening_review','weekly_plan','weekly_review')",
            name="ck_ai_reviews_type",
        ),
    )
    op.create_index("ix_ai_reviews_user_type_period", "ai_reviews", ["user_id", "review_type", "period_start"])

    # 12. ai_usage_logs
    op.create_table(
        "ai_usage_logs",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feature", sa.String(length=32), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="ok"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('ok','fallback','error')", name="ck_ai_usage_logs_status"),
    )
    op.create_index("ix_ai_usage_logs_user_created", "ai_usage_logs", ["user_id", "created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    op.drop_table("ai_usage_logs")
    op.drop_table("ai_reviews")
    op.drop_table("ai_plan_changes")
    op.drop_table("ai_schedule_blocks")
    op.drop_table("ai_daily_plans")
    op.drop_table("user_travel_plans")
    op.drop_table("user_saved_locations")
    op.drop_table("ai_messages")
    op.drop_table("ai_conversations")
    op.drop_table("ai_memories")
    op.drop_table("ai_profiles")

    prev_check = (
        "type IN ('deadline_reminder','overdue','status_change','completion','security','system',"
        "'task_reminder','habit_reminder','goal_deadline','project_milestone','focus_complete')"
    )
    if is_sqlite:
        with op.batch_alter_table("notifications") as batch_op:
            batch_op.drop_constraint("ck_notifications_type", type_="check")
            batch_op.create_check_constraint("ck_notifications_type", prev_check)
    else:
        op.drop_constraint("ck_notifications_type", "notifications", type_="check")
        op.create_check_constraint("ck_notifications_type", "notifications", prev_check)
