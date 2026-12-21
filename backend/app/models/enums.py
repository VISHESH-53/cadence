"""Domain enumerations shared across models, schemas, and services."""

from __future__ import annotations

from enum import StrEnum


class AuthProvider(StrEnum):
    EMAIL = "email"
    GOOGLE = "google"
    BOTH = "both"


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"


class ThemeMode(StrEnum):
    SYSTEM = "system"
    LIGHT = "light"
    DARK = "dark"


class WeekStart(StrEnum):
    MONDAY = "monday"
    SUNDAY = "sunday"


class TrackerStatus(StrEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class TrackerPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class MetricUnit(StrEnum):
    PERCENT = "percent"
    COUNT = "count"
    HOURS = "hours"
    BOOLEAN = "boolean"
    CUSTOM = "custom"


class NotificationType(StrEnum):
    DEADLINE_REMINDER = "deadline_reminder"
    OVERDUE = "overdue"
    STATUS_CHANGE = "status_change"
    COMPLETION = "completion"
    SECURITY = "security"
    SYSTEM = "system"
    TASK_REMINDER = "task_reminder"
    HABIT_REMINDER = "habit_reminder"
    GOAL_DEADLINE = "goal_deadline"
    PROJECT_MILESTONE = "project_milestone"
    FOCUS_COMPLETE = "focus_complete"
    AI_BRIEFING = "ai_briefing"
    AI_EVENING_REVIEW = "ai_evening_review"
    AI_WEEKLY_PLAN = "ai_weekly_plan"
    AI_PLAN_PROPOSAL = "ai_plan_proposal"


class TaskStatus(StrEnum):
    INBOX = "inbox"
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"


class ProjectStatus(StrEnum):
    PLANNING = "planning"
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class HabitTrackingType(StrEnum):
    BOOLEAN = "boolean"
    NUMERIC = "numeric"
    DURATION = "duration"


class HabitFrequencyType(StrEnum):
    DAILY = "daily"
    WEEKDAYS = "weekdays"
    WEEKLY_DAYS = "weekly_days"
    CUSTOM_INTERVAL = "custom_interval"


class FocusMode(StrEnum):
    POMODORO = "pomodoro"
    SHORT_BREAK = "short_break"
    LONG_BREAK = "long_break"
    CUSTOM = "custom"


class FocusSessionStatus(StrEnum):
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    STOPPED = "stopped"


ALLOWED_COLOR_TOKENS = (
    "slate",
    "blue",
    "emerald",
    "amber",
    "rose",
    "violet",
    "cyan",
    "orange",
)
