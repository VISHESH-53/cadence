"""Add productivity platform tables: projects, tasks, habits, goals, calendar, my day, focus.

Revision ID: 20261219_0002
Revises: 20261219_0001
Create Date: 2026-12-19 13:00:00+00:00
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261219_0002"
down_revision: Union[str, None] = "20261219_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type() -> sa.types.TypeEngine:
    return postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    # 1. Extend user_preferences cleanly (preserving existing rows)
    with op.batch_alter_table("user_preferences") as batch_op:
        batch_op.add_column(sa.Column("task_reminders", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("habit_reminders", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("goal_deadline_alerts", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("project_milestone_alerts", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("focus_completion_notifications", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch_op.add_column(sa.Column("daily_focus_target_minutes", sa.Integer(), nullable=False, server_default="120"))

    # 2. Expand notifications type CHECK constraint cleanly (preserving existing rows)
    new_check = (
        "type IN ('deadline_reminder','overdue','status_change','completion','security','system',"
        "'task_reminder','habit_reminder','goal_deadline','project_milestone','focus_complete')"
    )
    if is_sqlite:
        with op.batch_alter_table("notifications") as batch_op:
            batch_op.drop_constraint("ck_notifications_type", type_="check")
            batch_op.create_check_constraint("ck_notifications_type", new_check)
    else:
        op.drop_constraint("ck_notifications_type", "notifications", type_="check")
        op.create_check_constraint("ck_notifications_type", "notifications", new_check)

    # 3. projects
    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("color", sa.String(length=24), nullable=False, server_default="blue"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('planning','active','on_hold','completed','archived')", name="ck_projects_status"),
        sa.CheckConstraint("priority IN ('low','medium','high','urgent')", name="ck_projects_priority"),
    )
    op.create_index("ix_projects_user_status", "projects", ["user_id", "deleted_at", "is_archived", "status"])

    # 4. project_milestones
    op.create_table(
        "project_milestones",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_project_milestones_project", "project_milestones", ["project_id", "sort_order"])
    op.create_index("ix_project_milestones_user_due", "project_milestones", ["user_id", "due_date"])

    # 5. task_templates
    op.create_table(
        "task_templates",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("title_template", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("estimated_minutes", sa.Integer(), nullable=True),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("tracker_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("subtask_titles_json", _json_type(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("priority IN ('low','medium','high','urgent')", name="ck_task_templates_priority"),
    )
    op.create_index("ix_task_templates_user", "task_templates", ["user_id"])

    # 6. tasks
    op.create_table(
        "tasks",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("tracker_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("template_id", sa.Uuid(), sa.ForeignKey("task_templates.id", ondelete="SET NULL"), nullable=True),
        sa.Column("parent_recurring_task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="inbox"),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reminder_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_minutes", sa.Integer(), nullable=True),
        sa.Column("actual_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_recurring", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("recurrence_frequency", sa.String(length=20), nullable=True),
        sa.Column("recurrence_interval", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("recurrence_weekdays_json", _json_type(), nullable=True),
        sa.Column("recurrence_until", sa.Date(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('inbox','todo','in_progress','blocked','done')", name="ck_tasks_status"),
        sa.CheckConstraint("priority IN ('low','medium','high','urgent')", name="ck_tasks_priority"),
        sa.CheckConstraint("estimated_minutes IS NULL OR estimated_minutes >= 0", name="ck_tasks_est_nonneg"),
        sa.CheckConstraint("actual_minutes >= 0", name="ck_tasks_actual_nonneg"),
    )
    op.create_index("ix_tasks_user_list", "tasks", ["user_id", "deleted_at", "status", "priority"])
    op.create_index("ix_tasks_user_due", "tasks", ["user_id", "deleted_at", "due_at"])
    op.create_index("ix_tasks_user_scheduled", "tasks", ["user_id", "deleted_at", "scheduled_start"])
    op.create_index("ix_tasks_user_project", "tasks", ["user_id", "deleted_at", "project_id"])
    op.create_index("ix_tasks_reminder_scan", "tasks", ["reminder_at", "status", "deleted_at"])

    # 7. task_subtasks
    op.create_table(
        "task_subtasks",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_task_subtasks_task", "task_subtasks", ["task_id", "sort_order"])

    # 8. task_dependencies
    op.create_table(
        "task_dependencies",
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("depends_on_task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("task_id != depends_on_task_id", name="ck_task_dep_no_self"),
    )

    # 9. task_comments
    op.create_table(
        "task_comments",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_task_comments_task", "task_comments", ["task_id", "created_at"])

    # 10. task_occurrences
    op.create_table(
        "task_occurrences",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("occurrence_date", sa.Date(), nullable=False),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="todo"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("task_id", "occurrence_date", name="uq_task_occurrences_task_date"),
    )
    op.create_index("ix_task_occurrences_user_date", "task_occurrences", ["user_id", "occurrence_date"])

    # 11. saved_filters
    op.create_table(
        "saved_filters",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_type", sa.String(length=24), nullable=False, server_default="task"),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("criteria_json", _json_type(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_saved_filters_user", "saved_filters", ["user_id", "entity_type"])

    # 12. habits
    op.create_table(
        "habits",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("color", sa.String(length=24), nullable=False, server_default="emerald"),
        sa.Column("tracking_type", sa.String(length=16), nullable=False, server_default="boolean"),
        sa.Column("target_value", sa.Numeric(10, 2), nullable=False, server_default="1.00"),
        sa.Column("unit_label", sa.String(length=24), nullable=True),
        sa.Column("frequency_type", sa.String(length=20), nullable=False, server_default="daily"),
        sa.Column("interval_days", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("target_weekdays_json", _json_type(), nullable=True),
        sa.Column("rest_weekdays_json", _json_type(), nullable=True),
        sa.Column("reminder_time", sa.String(length=5), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("is_paused", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("tracking_type IN ('boolean','numeric','duration')", name="ck_habits_tracking_type"),
        sa.CheckConstraint("frequency_type IN ('daily','weekdays','weekly_days','custom_interval')", name="ck_habits_frequency_type"),
        sa.CheckConstraint("target_value > 0", name="ck_habits_target_positive"),
        sa.CheckConstraint("interval_days >= 1", name="ck_habits_interval_positive"),
    )
    op.create_index("ix_habits_user_active", "habits", ["user_id", "deleted_at", "is_paused"])

    # 13. habit_logs
    op.create_table(
        "habit_logs",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("habit_id", sa.Uuid(), sa.ForeignKey("habits.id", ondelete="CASCADE"), nullable=False),
        sa.Column("log_date", sa.Date(), nullable=False),
        sa.Column("value", sa.Numeric(10, 2), nullable=False, server_default="1.00"),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("logged_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("habit_id", "log_date", name="uq_habit_logs_habit_date"),
        sa.CheckConstraint("value >= 0", name="ck_habit_logs_value_nonneg"),
    )
    op.create_index("ix_habit_logs_user_date", "habit_logs", ["user_id", "log_date"])
    op.create_index("ix_habit_logs_habit_date", "habit_logs", ["habit_id", "log_date"])

    # 14. goals
    op.create_table(
        "goals",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("tracker_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="not_started"),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("unit_label", sa.String(length=24), nullable=False, server_default="%"),
        sa.Column("target_value", sa.Numeric(12, 2), nullable=False, server_default="100.00"),
        sa.Column("current_value", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
        sa.Column("progress_pct", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('not_started','in_progress','paused','completed','archived')", name="ck_goals_status"),
        sa.CheckConstraint("priority IN ('low','medium','high','urgent')", name="ck_goals_priority"),
        sa.CheckConstraint("target_value > 0", name="ck_goals_target_positive"),
        sa.CheckConstraint("current_value >= 0", name="ck_goals_current_nonneg"),
        sa.CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="ck_goals_pct_range"),
    )
    op.create_index("ix_goals_user_status", "goals", ["user_id", "deleted_at", "status"])
    op.create_index("ix_goals_user_due", "goals", ["user_id", "deleted_at", "due_date"])

    # 15. goal_milestones
    op.create_table(
        "goal_milestones",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("goal_id", sa.Uuid(), sa.ForeignKey("goals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_goal_milestones_goal", "goal_milestones", ["goal_id", "sort_order"])

    # 16. goal_progress_entries
    op.create_table(
        "goal_progress_entries",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("goal_id", sa.Uuid(), sa.ForeignKey("goals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("delta_value", sa.Numeric(12, 2), nullable=False),
        sa.Column("recorded_value", sa.Numeric(12, 2), nullable=False),
        sa.Column("progress_pct", sa.Numeric(5, 2), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("logged_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_goal_progress_goal_logged", "goal_progress_entries", ["goal_id", "logged_at"])

    # 17. goal_task_links
    op.create_table(
        "goal_task_links",
        sa.Column("goal_id", sa.Uuid(), sa.ForeignKey("goals.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 18. goal_habit_links
    op.create_table(
        "goal_habit_links",
        sa.Column("goal_id", sa.Uuid(), sa.ForeignKey("goals.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("habit_id", sa.Uuid(), sa.ForeignKey("habits.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # 19. calendar_recurrence_rules
    op.create_table(
        "calendar_recurrence_rules",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("frequency", sa.String(length=20), nullable=False),
        sa.Column("interval", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("by_weekdays_json", _json_type(), nullable=True),
        sa.Column("until_date", sa.Date(), nullable=True),
        sa.Column("count_limit", sa.Integer(), nullable=True),
        sa.Column("exception_dates_json", _json_type(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("frequency IN ('daily','weekdays','weekly','monthly','yearly')", name="ck_calendar_rrule_frequency"),
        sa.CheckConstraint("interval >= 1", name="ck_calendar_rrule_interval_positive"),
    )

    # 20. calendar_events
    op.create_table(
        "calendar_events",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recurrence_rule_id", sa.Uuid(), sa.ForeignKey("calendar_recurrence_rules.id", ondelete="SET NULL"), nullable=True),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("goal_id", sa.Uuid(), sa.ForeignKey("goals.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("event_type", sa.String(length=20), nullable=False, server_default="event"),
        sa.Column("color", sa.String(length=24), nullable=False, server_default="blue"),
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("all_day", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("reminder_minutes_before", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("event_type IN ('event','focus','milestone','deadline','habit')", name="ck_calendar_events_type"),
    )
    op.create_index("ix_calendar_events_user_window", "calendar_events", ["user_id", "deleted_at", "start_at", "end_at"])

    # 21. daily_plans
    op.create_table(
        "daily_plans",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_date", sa.Date(), nullable=False),
        sa.Column("daily_goals_text", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "plan_date", name="uq_daily_plans_user_date"),
    )
    op.create_index("ix_daily_plans_user_date", "daily_plans", ["user_id", "plan_date"])

    # 22. daily_priorities
    op.create_table(
        "daily_priorities",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("daily_plan_id", sa.Uuid(), sa.ForeignKey("daily_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("daily_plan_id", "rank", name="uq_daily_priorities_plan_rank"),
        sa.CheckConstraint("rank >= 1 AND rank <= 3", name="ck_daily_priorities_rank"),
    )

    # 23. daily_notes
    op.create_table(
        "daily_notes",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("daily_plan_id", sa.Uuid(), sa.ForeignKey("daily_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("daily_plan_id", name="uq_daily_notes_plan"),
    )

    # 24. focus_sessions
    op.create_table(
        "focus_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True),
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("label", sa.String(length=160), nullable=True),
        sa.Column("mode", sa.String(length=20), nullable=False, server_default="pomodoro"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="running"),
        sa.Column("planned_seconds", sa.Integer(), nullable=False, server_default="1500"),
        sa.Column("elapsed_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("actual_seconds", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("interruptions", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_resumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("mode IN ('pomodoro','short_break','long_break','custom')", name="ck_focus_sessions_mode"),
        sa.CheckConstraint("status IN ('running','paused','completed','stopped')", name="ck_focus_sessions_status"),
        sa.CheckConstraint("planned_seconds > 0", name="ck_focus_sessions_planned_positive"),
        sa.CheckConstraint("actual_seconds >= 0", name="ck_focus_sessions_actual_nonneg"),
        sa.CheckConstraint("interruptions >= 0", name="ck_focus_sessions_interruptions_nonneg"),
    )
    op.create_index("ix_focus_sessions_user_started", "focus_sessions", ["user_id", "started_at"])
    op.create_index("ix_focus_sessions_user_status", "focus_sessions", ["user_id", "status"])


def downgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    op.drop_table("focus_sessions")
    op.drop_table("daily_notes")
    op.drop_table("daily_priorities")
    op.drop_table("daily_plans")
    op.drop_table("calendar_events")
    op.drop_table("calendar_recurrence_rules")
    op.drop_table("goal_habit_links")
    op.drop_table("goal_task_links")
    op.drop_table("goal_progress_entries")
    op.drop_table("goal_milestones")
    op.drop_table("goals")
    op.drop_table("habit_logs")
    op.drop_table("habits")
    op.drop_table("saved_filters")
    op.drop_table("task_occurrences")
    op.drop_table("task_comments")
    op.drop_table("task_dependencies")
    op.drop_table("task_subtasks")
    op.drop_table("tasks")
    op.drop_table("task_templates")
    op.drop_table("project_milestones")
    op.drop_table("projects")

    old_check = "type IN ('deadline_reminder','overdue','status_change','completion','security','system')"
    if is_sqlite:
        with op.batch_alter_table("notifications") as batch_op:
            batch_op.drop_constraint("ck_notifications_type", type_="check")
            batch_op.create_check_constraint("ck_notifications_type", old_check)
    else:
        op.drop_constraint("ck_notifications_type", "notifications", type_="check")
        op.create_check_constraint("ck_notifications_type", "notifications", old_check)

    with op.batch_alter_table("user_preferences") as batch_op:
        batch_op.drop_column("daily_focus_target_minutes")
        batch_op.drop_column("focus_completion_notifications")
        batch_op.drop_column("project_milestone_alerts")
        batch_op.drop_column("goal_deadline_alerts")
        batch_op.drop_column("habit_reminders")
        batch_op.drop_column("task_reminders")
