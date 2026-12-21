"""Add platform upgrades: habit freeze, external calendar sync, Google Calendar connections, push subs, share links.

Revision ID: 20261221_0004
Revises: 20261221_0003
Create Date: 2026-12-21 17:15:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261221_0004"
down_revision: Union[str, None] = "20261221_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("habit_logs") as batch_op:
        batch_op.add_column(sa.Column("is_freeze", sa.Boolean(), nullable=False, server_default=sa.false()))

    with op.batch_alter_table("calendar_events") as batch_op:
        batch_op.add_column(sa.Column("external_source", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("external_id", sa.String(length=160), nullable=True))
    op.create_index(
        "ix_calendar_events_external",
        "calendar_events",
        ["user_id", "external_source", "external_id"],
    )

    op.create_table(
        "google_calendar_connections",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("encrypted_access_token", sa.Text(), nullable=True),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=True),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calendar_id", sa.String(length=160), nullable=False, server_default="primary"),
        sa.Column("sync_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", name="uq_gcal_conn_user"),
    )

    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False),
        sa.Column("p256dh", sa.String(length=255), nullable=False),
        sa.Column("auth", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_push_subs_user", "push_subscriptions", ["user_id"])

    op.create_table(
        "shared_progress_links",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False, server_default="Progress snapshot"),
        sa.Column("include_goals", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("include_habits", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("include_trackers", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("token", name="uq_shared_progress_links_token"),
    )
    op.create_index("ix_shared_progress_links_user", "shared_progress_links", ["user_id"])


def downgrade() -> None:
    op.drop_table("shared_progress_links")
    op.drop_table("push_subscriptions")
    op.drop_table("google_calendar_connections")
    op.drop_index("ix_calendar_events_external", table_name="calendar_events")
    with op.batch_alter_table("calendar_events") as batch_op:
        batch_op.drop_column("external_id")
        batch_op.drop_column("external_source")
    with op.batch_alter_table("habit_logs") as batch_op:
        batch_op.drop_column("is_freeze")
