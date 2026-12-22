"""Add extension tokens, screen time entries, automation rules, and automation events.

Revision ID: 20261222_0005
Revises: 20261221_0004
Create Date: 2026-12-22 15:40:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261222_0005"
down_revision: Union[str, None] = "20261221_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "extension_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False, server_default="Chrome Extension"),
        sa.Column("token_prefix", sa.String(length=16), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_extension_tokens_hash"),
    )
    op.create_index("ix_extension_tokens_user", "extension_tokens", ["user_id"])

    op.create_table(
        "screen_time_entries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("domain", sa.String(length=160), nullable=False),
        sa.Column("category", sa.String(length=16), nullable=False, server_default="neutral"),
        sa.Column("seconds_active", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "entry_date", "domain", name="uq_screen_time_user_date_domain"),
        sa.CheckConstraint("seconds_active >= 0", name="ck_screen_time_seconds_nonneg"),
        sa.CheckConstraint(
            "category IN ('productive','neutral','distracting')",
            name="ck_screen_time_category",
        ),
    )
    op.create_index("ix_screen_time_user_date", "screen_time_entries", ["user_id", "entry_date"])

    op.create_table(
        "automation_rules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("trigger_type", sa.String(length=32), nullable=False),
        sa.Column("domain_filter", sa.String(length=160), nullable=True),
        sa.Column("keyword_filter", sa.String(length=300), nullable=True),
        sa.Column("threshold_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target_type", sa.String(length=16), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("increment_value", sa.Numeric(10, 2), nullable=False, server_default="1.00"),
        sa.Column("auto_apply", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "trigger_type IN ('leetcode_accepted','video_completed','domain_minutes')",
            name="ck_automation_rules_trigger",
        ),
        sa.CheckConstraint(
            "target_type IN ('habit','task','tracker')",
            name="ck_automation_rules_target",
        ),
        sa.CheckConstraint("threshold_minutes >= 0", name="ck_automation_rules_threshold_nonneg"),
        sa.CheckConstraint("increment_value > 0", name="ck_automation_rules_increment_pos"),
    )
    op.create_index("ix_automation_rules_user", "automation_rules", ["user_id", "enabled"])

    op.create_table(
        "automation_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rule_id", sa.Uuid(), sa.ForeignKey("automation_rules.id", ondelete="SET NULL"), nullable=True),
        sa.Column("trigger_type", sa.String(length=32), nullable=False),
        sa.Column("external_ref", sa.String(length=200), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("applied_entity_type", sa.String(length=16), nullable=True),
        sa.Column("applied_entity_id", sa.Uuid(), nullable=True),
        sa.Column("applied_progress_entry_id", sa.Uuid(), nullable=True),
        sa.Column("previous_state_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "user_id",
            "rule_id",
            "external_ref",
            "event_date",
            name="uq_automation_events_dedupe",
        ),
        sa.CheckConstraint(
            "status IN ('applied','pending','undone','rejected')",
            name="ck_automation_events_status",
        ),
    )
    op.create_index("ix_automation_events_user_created", "automation_events", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_automation_events_user_created", table_name="automation_events")
    op.drop_table("automation_events")
    op.drop_index("ix_automation_rules_user", table_name="automation_rules")
    op.drop_table("automation_rules")
    op.drop_index("ix_screen_time_user_date", table_name="screen_time_entries")
    op.drop_table("screen_time_entries")
    op.drop_index("ix_extension_tokens_user", table_name="extension_tokens")
    op.drop_table("extension_tokens")
