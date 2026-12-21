"""Pydantic v2 schemas for Projects, Tasks, Habits, Goals, Calendar, My Day, Focus, Search, and Productivity Analytics."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

ColorToken = Literal["slate", "blue", "emerald", "amber", "rose", "violet", "cyan", "orange"]
PriorityLiteral = Literal["low", "medium", "high", "urgent"]
TaskStatusLiteral = Literal["inbox", "todo", "in_progress", "blocked", "done"]
ProjectStatusLiteral = Literal["planning", "active", "on_hold", "completed", "archived"]
GoalStatusLiteral = Literal["not_started", "in_progress", "paused", "completed", "archived"]
RecurrenceFreqLiteral = Literal["daily", "weekdays", "weekly", "monthly", "yearly"]
HabitFreqLiteral = Literal["daily", "weekdays", "weekly_days", "custom_interval"]
HabitTrackLiteral = Literal["boolean", "numeric", "duration"]
FocusModeLiteral = Literal["pomodoro", "short_break", "long_break", "custom"]
FocusStatusLiteral = Literal["running", "paused", "completed", "stopped"]
CalendarEventTypeLiteral = Literal["event", "focus", "milestone", "deadline", "habit"]


# ==================== PROJECTS ====================
class ProjectMilestoneCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    due_date: datetime | None = None
    sort_order: int = Field(default=0, ge=0, le=9999)


class ProjectMilestoneUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    due_date: datetime | None = None
    clear_due_date: bool = False
    is_completed: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)


class ProjectMilestoneResponse(BaseModel):
    id: UUID
    project_id: UUID
    title: str
    description: str | None = None
    due_date: datetime | None = None
    is_completed: bool
    completed_at: datetime | None = None
    sort_order: int
    created_at: datetime


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    description: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=10000)
    color: ColorToken = "blue"
    status: ProjectStatusLiteral = "active"
    priority: PriorityLiteral = "medium"
    start_date: date | None = None
    due_date: datetime | None = None


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=140)
    description: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=10000)
    color: ColorToken | None = None
    status: ProjectStatusLiteral | None = None
    priority: PriorityLiteral | None = None
    start_date: date | None = None
    due_date: datetime | None = None
    clear_due_date: bool = False
    is_archived: bool | None = None


class ProjectResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    notes: str | None = None
    color: ColorToken
    status: ProjectStatusLiteral
    priority: PriorityLiteral
    start_date: date | None = None
    due_date: datetime | None = None
    completed_at: datetime | None = None
    is_archived: bool
    task_count: int = 0
    completed_task_count: int = 0
    completion_pct: float = 0.0
    milestone_count: int = 0
    completed_milestone_count: int = 0
    focus_minutes_total: int = 0
    milestones: list[ProjectMilestoneResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ==================== TASKS ====================
class SubtaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    sort_order: int = Field(default=0, ge=0, le=9999)


class SubtaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    is_completed: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)


class SubtaskResponse(BaseModel):
    id: UUID
    task_id: UUID
    title: str
    is_completed: bool
    completed_at: datetime | None = None
    sort_order: int


class TaskCommentCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class TaskCommentResponse(BaseModel):
    id: UUID
    task_id: UUID
    body: str
    created_at: datetime
    updated_at: datetime


class TaskDependencyRef(BaseModel):
    id: UUID
    title: str
    status: TaskStatusLiteral


class TaskOccurrenceResponse(BaseModel):
    id: UUID
    task_id: UUID
    occurrence_date: date
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    status: str
    completed_at: datetime | None = None


class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=10000)
    status: TaskStatusLiteral = "inbox"
    priority: PriorityLiteral = "medium"
    project_id: UUID | None = None
    category_id: UUID | None = None
    template_id: UUID | None = None
    due_at: datetime | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    reminder_at: datetime | None = None
    estimated_minutes: int | None = Field(default=None, ge=0, le=10000)
    actual_minutes: int = Field(default=0, ge=0, le=100000)
    is_recurring: bool = False
    recurrence_frequency: RecurrenceFreqLiteral | None = None
    recurrence_interval: int = Field(default=1, ge=1, le=365)
    recurrence_weekdays: list[int] = Field(default_factory=list, max_length=7)
    recurrence_until: date | None = None
    subtasks: list[str] = Field(default_factory=list, max_length=50)
    depends_on_ids: list[UUID] = Field(default_factory=list, max_length=20)


class TaskUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=10000)
    status: TaskStatusLiteral | None = None
    priority: PriorityLiteral | None = None
    project_id: UUID | None = None
    clear_project: bool = False
    category_id: UUID | None = None
    clear_category: bool = False
    due_at: datetime | None = None
    clear_due_at: bool = False
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    clear_schedule: bool = False
    reminder_at: datetime | None = None
    clear_reminder: bool = False
    estimated_minutes: int | None = Field(default=None, ge=0, le=10000)
    actual_minutes: int | None = Field(default=None, ge=0, le=100000)
    sort_order: int | None = Field(default=None, ge=0, le=100000)
    is_recurring: bool | None = None
    recurrence_frequency: RecurrenceFreqLiteral | None = None
    recurrence_interval: int | None = Field(default=None, ge=1, le=365)
    recurrence_weekdays: list[int] | None = Field(default=None, max_length=7)
    recurrence_until: date | None = None


class TaskBulkUpdateRequest(BaseModel):
    task_ids: list[UUID] = Field(min_length=1, max_length=100)
    status: TaskStatusLiteral | None = None
    priority: PriorityLiteral | None = None
    project_id: UUID | None = None
    clear_project: bool = False
    due_at: datetime | None = None
    clear_due_at: bool = False


class TaskBulkDeleteRequest(BaseModel):
    task_ids: list[UUID] = Field(min_length=1, max_length=100)


class TaskReorderRequest(BaseModel):
    ordered_ids: list[UUID] = Field(min_length=1, max_length=200)


class TaskResponse(BaseModel):
    id: UUID
    title: str
    description: str | None = None
    notes: str | None = None
    status: TaskStatusLiteral
    priority: PriorityLiteral
    project_id: UUID | None = None
    project_name: str | None = None
    project_color: ColorToken | None = None
    category_id: UUID | None = None
    category_name: str | None = None
    due_at: datetime | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    reminder_at: datetime | None = None
    estimated_minutes: int | None = None
    actual_minutes: int
    sort_order: int
    is_overdue: bool
    is_recurring: bool
    recurrence_frequency: RecurrenceFreqLiteral | None = None
    recurrence_interval: int
    recurrence_weekdays: list[int] = Field(default_factory=list)
    recurrence_until: date | None = None
    completed_at: datetime | None = None
    subtask_count: int = 0
    completed_subtask_count: int = 0
    subtasks: list[SubtaskResponse] = Field(default_factory=list)
    comments: list[TaskCommentResponse] = Field(default_factory=list)
    dependencies: list[TaskDependencyRef] = Field(default_factory=list)
    blocked_by_count: int = 0
    occurrences: list[TaskOccurrenceResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class TaskTemplateCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    title_template: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    notes: str | None = Field(default=None, max_length=10000)
    priority: PriorityLiteral = "medium"
    estimated_minutes: int | None = Field(default=None, ge=0, le=10000)
    category_id: UUID | None = None
    project_id: UUID | None = None
    subtask_titles: list[str] = Field(default_factory=list, max_length=50)


class TaskTemplateResponse(BaseModel):
    id: UUID
    name: str
    title_template: str
    description: str | None = None
    notes: str | None = None
    priority: PriorityLiteral
    estimated_minutes: int | None = None
    category_id: UUID | None = None
    project_id: UUID | None = None
    subtask_titles: list[str] = Field(default_factory=list)
    created_at: datetime


class SavedFilterCreateRequest(BaseModel):
    entity_type: Literal["task"] = "task"
    name: str = Field(min_length=1, max_length=80)
    criteria_json: dict[str, Any]


class SavedFilterResponse(BaseModel):
    id: UUID
    entity_type: str
    name: str
    criteria_json: dict[str, Any]
    created_at: datetime


# ==================== HABITS ====================
class HabitCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    color: ColorToken = "emerald"
    tracking_type: HabitTrackLiteral = "boolean"
    target_value: Decimal = Field(default=Decimal("1"), gt=0, max_digits=10, decimal_places=2)
    unit_label: str | None = Field(default=None, max_length=24)
    frequency_type: HabitFreqLiteral = "daily"
    interval_days: int = Field(default=1, ge=1, le=365)
    target_weekdays: list[int] = Field(default_factory=list, max_length=7)
    rest_weekdays: list[int] = Field(default_factory=list, max_length=7)
    reminder_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    start_date: date | None = None


class HabitUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    color: ColorToken | None = None
    tracking_type: HabitTrackLiteral | None = None
    target_value: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    unit_label: str | None = Field(default=None, max_length=24)
    frequency_type: HabitFreqLiteral | None = None
    interval_days: int | None = Field(default=None, ge=1, le=365)
    target_weekdays: list[int] | None = Field(default=None, max_length=7)
    rest_weekdays: list[int] | None = Field(default=None, max_length=7)
    reminder_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    clear_reminder: bool = False
    is_paused: bool | None = None


class HabitLogRequest(BaseModel):
    log_date: date | None = None
    value: Decimal = Field(default=Decimal("1"), ge=0, max_digits=10, decimal_places=2)
    completed: bool | None = None
    is_freeze: bool = False
    note: str | None = Field(default=None, max_length=1000)


class HabitLogResponse(BaseModel):
    id: UUID
    habit_id: UUID
    log_date: date
    value: float
    completed: bool
    is_freeze: bool = False
    note: str | None = None
    logged_at: datetime


class HabitResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    color: ColorToken
    tracking_type: HabitTrackLiteral
    target_value: float
    unit_label: str | None = None
    frequency_type: HabitFreqLiteral
    interval_days: int
    target_weekdays: list[int] = Field(default_factory=list)
    rest_weekdays: list[int] = Field(default_factory=list)
    reminder_time: str | None = None
    start_date: date
    is_paused: bool
    current_streak: int = 0
    longest_streak: int = 0
    completion_pct_30d: float = 0.0
    scheduled_today: bool = True
    completed_today: bool = False
    frozen_today: bool = False
    today_value: float = 0.0
    week_days: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime


class HabitDetailResponse(HabitResponse):
    logs: list[HabitLogResponse] = Field(default_factory=list)
    heatmap: list[dict[str, Any]] = Field(default_factory=list)
    weekly_report: list[dict[str, Any]] = Field(default_factory=list)


# ==================== GOALS ====================
class GoalMilestoneCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    due_date: datetime | None = None
    sort_order: int = Field(default=0, ge=0, le=9999)


class GoalMilestoneUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    due_date: datetime | None = None
    clear_due_date: bool = False
    is_completed: bool | None = None


class GoalMilestoneResponse(BaseModel):
    id: UUID
    goal_id: UUID
    title: str
    due_date: datetime | None = None
    is_completed: bool
    completed_at: datetime | None = None
    sort_order: int


class GoalCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    category_id: UUID | None = None
    status: GoalStatusLiteral = "not_started"
    priority: PriorityLiteral = "medium"
    unit_label: str = Field(default="%", min_length=1, max_length=24)
    target_value: Decimal = Field(default=Decimal("100"), gt=0, max_digits=12, decimal_places=2)
    current_value: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    start_date: date | None = None
    due_date: datetime | None = None
    task_ids: list[UUID] = Field(default_factory=list, max_length=50)
    habit_ids: list[UUID] = Field(default_factory=list, max_length=20)


class GoalUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    category_id: UUID | None = None
    clear_category: bool = False
    status: GoalStatusLiteral | None = None
    priority: PriorityLiteral | None = None
    unit_label: str | None = Field(default=None, min_length=1, max_length=24)
    target_value: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    start_date: date | None = None
    due_date: datetime | None = None
    clear_due_date: bool = False
    task_ids: list[UUID] | None = Field(default=None, max_length=50)
    habit_ids: list[UUID] | None = Field(default=None, max_length=20)


class GoalProgressCreateRequest(BaseModel):
    mode: Literal["increment", "set"] = "increment"
    value: Decimal = Field(max_digits=12, decimal_places=2)
    note: str | None = Field(default=None, max_length=2000)
    entry_date: date | None = None


class GoalProgressEntryResponse(BaseModel):
    id: UUID
    goal_id: UUID
    delta_value: float
    recorded_value: float
    progress_pct: float
    note: str | None = None
    entry_date: date
    logged_at: datetime


class GoalResponse(BaseModel):
    id: UUID
    title: str
    description: str | None = None
    category_id: UUID | None = None
    category_name: str | None = None
    category_color: ColorToken | None = None
    status: GoalStatusLiteral
    priority: PriorityLiteral
    unit_label: str
    target_value: float
    current_value: float
    progress_pct: float
    is_overdue: bool
    start_date: date | None = None
    due_date: datetime | None = None
    completed_at: datetime | None = None
    milestones: list[GoalMilestoneResponse] = Field(default_factory=list)
    linked_tasks: list[TaskDependencyRef] = Field(default_factory=list)
    linked_habits: list[dict[str, Any]] = Field(default_factory=list)
    progress_entries: list[GoalProgressEntryResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ==================== CALENDAR ====================
class RecurrenceInput(BaseModel):
    frequency: RecurrenceFreqLiteral
    interval: int = Field(default=1, ge=1, le=365)
    by_weekdays: list[int] = Field(default_factory=list, max_length=7)
    until_date: date | None = None
    count_limit: int | None = Field(default=None, ge=1, le=500)


class CalendarEventCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    event_type: CalendarEventTypeLiteral = "event"
    color: ColorToken = "blue"
    start_at: datetime
    end_at: datetime
    all_day: bool = False
    reminder_minutes_before: int | None = Field(default=None, ge=0, le=10080)
    task_id: UUID | None = None
    project_id: UUID | None = None
    goal_id: UUID | None = None
    recurrence: RecurrenceInput | None = None


class CalendarEventUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    event_type: CalendarEventTypeLiteral | None = None
    color: ColorToken | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    all_day: bool | None = None
    reminder_minutes_before: int | None = Field(default=None, ge=0, le=10080)
    task_id: UUID | None = None
    clear_task: bool = False
    project_id: UUID | None = None
    clear_project: bool = False
    goal_id: UUID | None = None
    clear_goal: bool = False
    recurrence: RecurrenceInput | None = None
    clear_recurrence: bool = False


class CalendarItemResponse(BaseModel):
    uid: str
    source_type: Literal["event", "task_scheduled", "task_deadline", "focus_session", "milestone", "habit", "goal_deadline"]
    source_id: UUID
    title: str
    description: str | None = None
    event_type: str
    color: ColorToken
    start_at: datetime
    end_at: datetime
    all_day: bool = False
    is_recurring: bool = False
    is_completed: bool = False
    draggable: bool = False
    task_id: UUID | None = None
    project_id: UUID | None = None
    goal_id: UUID | None = None
    recurrence: dict[str, Any] | None = None


# ==================== MY DAY ====================
class DailyPriorityItem(BaseModel):
    rank: int = Field(ge=1, le=3)
    title: str = Field(min_length=1, max_length=200)
    task_id: UUID | None = None
    is_completed: bool = False


class DailyPlanUpdateRequest(BaseModel):
    daily_goals_text: str | None = Field(default=None, max_length=4000)
    note_content: str | None = Field(default=None, max_length=20000)
    priorities: list[DailyPriorityItem] | None = Field(default=None, max_length=3)


class DailyPlanResponse(BaseModel):
    plan_date: date
    timezone: str
    daily_goals_text: str | None = None
    note_content: str = ""
    priorities: list[dict[str, Any]] = Field(default_factory=list)
    scheduled_tasks: list[TaskResponse] = Field(default_factory=list)
    due_today_tasks: list[TaskResponse] = Field(default_factory=list)
    overdue_tasks: list[TaskResponse] = Field(default_factory=list)
    completed_today_tasks: list[TaskResponse] = Field(default_factory=list)
    upcoming_events: list[CalendarItemResponse] = Field(default_factory=list)
    habits_today: list[HabitResponse] = Field(default_factory=list)
    focus_sessions_today: list[FocusSessionResponse] = Field(default_factory=list)
    active_goals: list[GoalResponse] = Field(default_factory=list)
    completion_pct: float = 0.0
    focus_minutes_today: int = 0
    focus_target_minutes: int = 120


# ==================== FOCUS SESSIONS ====================
class FocusStartRequest(BaseModel):
    mode: FocusModeLiteral = "pomodoro"
    planned_minutes: int | None = Field(default=None, ge=1, le=240)
    label: str | None = Field(default=None, max_length=160)
    task_id: UUID | None = None
    project_id: UUID | None = None


class FocusActionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=4000)
    interruptions: int | None = Field(default=None, ge=0, le=500)
    sync_task_duration: bool = True


class FocusSessionResponse(BaseModel):
    id: UUID
    task_id: UUID | None = None
    task_title: str | None = None
    project_id: UUID | None = None
    project_name: str | None = None
    label: str | None = None
    mode: FocusModeLiteral
    status: FocusStatusLiteral
    planned_seconds: int
    elapsed_seconds: int
    remaining_seconds: int
    actual_seconds: int
    interruptions: int
    notes: str | None = None
    started_at: datetime
    last_resumed_at: datetime | None = None
    ended_at: datetime | None = None


class FocusAnalyticsResponse(BaseModel):
    daily_minutes: int
    weekly_minutes: int
    monthly_minutes: int
    average_session_minutes: float
    total_sessions: int
    completed_sessions: int
    daily_series: list[dict[str, Any]]
    by_project: list[dict[str, Any]]
    by_task: list[dict[str, Any]]


# ==================== GLOBAL SEARCH ====================
class SearchResultItem(BaseModel):
    entity_type: Literal["task", "project", "habit", "goal", "tracker", "event"]
    id: UUID
    title: str
    subtitle: str | None = None
    href: str
    color: ColorToken | None = None
    status: str | None = None


class GlobalSearchResponse(BaseModel):
    query: str
    results: list[SearchResultItem]


# ==================== EXTENDED ANALYTICS ====================
class ProductivityScoreBreakdown(BaseModel):
    score: float
    task_score: float
    task_weight: float
    habit_score: float
    habit_weight: float
    focus_score: float
    focus_weight: float
    goal_score: float
    goal_weight: float
    explanation: str


class ExtendedAnalyticsResponse(BaseModel):
    date_from: date
    date_to: date
    productivity_score: ProductivityScoreBreakdown
    task_analytics: dict[str, Any]
    habit_analytics: dict[str, Any]
    focus_analytics: FocusAnalyticsResponse
    goal_analytics: dict[str, Any]
