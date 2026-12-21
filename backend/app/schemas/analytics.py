"""Dashboard and analytics schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.engagement import ActivityLogResponse
from app.schemas.tracker import TrackerResponse


class DashboardKPIs(BaseModel):
    total_trackers: int
    completed_trackers: int
    pending_trackers: int
    in_progress_trackers: int
    overdue_trackers: int
    archived_trackers: int
    completion_pct: float
    average_progress_pct: float
    entries_last_7_days: int
    entries_last_30_days: int
    active_streak_days: int


class DailyActivityPoint(BaseModel):
    date: str
    label: str
    entries: int
    completed: int
    delta_sum: float


class MonthlyProgressPoint(BaseModel):
    month: str
    entries: int
    completed: int
    avg_progress_pct: float


class CategoryPerformancePoint(BaseModel):
    category_id: str | None = None
    name: str
    color: str
    total: int
    completed: int
    avg_progress_pct: float
    completion_pct: float


class DashboardResponse(BaseModel):
    kpis: DashboardKPIs
    weekly_activity: list[DailyActivityPoint]
    monthly_progress: list[MonthlyProgressPoint]
    category_breakdown: list[CategoryPerformancePoint]
    upcoming_deadlines: list[TrackerResponse]
    recent_activity: list[ActivityLogResponse]


class WeekdayPatternPoint(BaseModel):
    weekday: str
    entries: int
    percentage: float


class StatusDistributionPoint(BaseModel):
    status: str
    label: str
    count: int


class PriorityDistributionPoint(BaseModel):
    priority: str
    label: str
    count: int


class PeriodComparison(BaseModel):
    current_label: str
    previous_label: str
    current_entries: int
    previous_entries: int
    entries_change_pct: float | None = None
    current_completed: int
    previous_completed: int
    completed_change_pct: float | None = None


class AnalyticsResponse(BaseModel):
    range: Literal["7d", "30d", "90d", "1y"]
    total_entries_in_range: int
    total_completed_in_range: int
    avg_daily_entries: float
    active_streak_days: int
    longest_streak_days: int
    completion_trend: list[DailyActivityPoint]
    status_distribution: list[StatusDistributionPoint]
    priority_distribution: list[PriorityDistributionPoint]
    weekday_patterns: list[WeekdayPatternPoint]
    weekly_comparison: PeriodComparison
    monthly_comparison: PeriodComparison
    category_performance: list[CategoryPerformancePoint]
    monthly_progress: list[MonthlyProgressPoint]
    generated_at: datetime
