"""Database-driven dashboard KPI and analytics service with Redis caching."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.redis_client import get_cache
from app.models.engagement import ActivityLog
from app.models.tracker import ProgressEntry, Tracker
from app.repositories.tracker_repository import TrackerRepository
from app.schemas.analytics import (
    AnalyticsResponse,
    CategoryPerformancePoint,
    DailyActivityPoint,
    DashboardKPIs,
    DashboardResponse,
    MonthlyProgressPoint,
    PeriodComparison,
    PriorityDistributionPoint,
    StatusDistributionPoint,
    WeekdayPatternPoint,
)
from app.schemas.engagement import ActivityLogResponse
from app.services.tracker_service import serialize_tracker


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _pct_change(current: int, previous: int) -> float | None:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100.0, 1)


def _compute_streaks(entry_dates: set[date], today: date) -> tuple[int, int]:
    if not entry_dates:
        return 0, 0
    # Active streak counts backwards from today (or yesterday if nothing logged today yet)
    cursor = today if today in entry_dates else today - timedelta(days=1)
    active = 0
    while cursor in entry_dates:
        active += 1
        cursor -= timedelta(days=1)

    sorted_dates = sorted(entry_dates)
    longest = 1
    run = 1
    for i in range(1, len(sorted_dates)):
        if (sorted_dates[i] - sorted_dates[i - 1]).days == 1:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 1
    return active, longest


def _build_monthly_points(
    entries: list[ProgressEntry], trackers: list[Tracker], today: date, months: int = 6
) -> list[MonthlyProgressPoint]:
    month_keys: list[tuple[int, int, str]] = []
    year, month = today.year, today.month
    for _ in range(months):
        month_keys.append((year, month, f"{year}-{month:02d}"))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    month_keys.reverse()

    entry_counts: dict[str, int] = defaultdict(int)
    pct_buckets: dict[str, list[float]] = defaultdict(list)
    completed_counts: dict[str, int] = defaultdict(int)

    for e in entries:
        mk = e.entry_date.strftime("%Y-%m")
        entry_counts[mk] += 1
        pct_buckets[mk].append(float(e.progress_pct))

    for t in trackers:
        if t.completed_at:
            mk = t.completed_at.strftime("%Y-%m")
            completed_counts[mk] += 1

    points: list[MonthlyProgressPoint] = []
    for y, m, mk in month_keys:
        label = date(y, m, 1).strftime("%b %Y")
        bucket = pct_buckets.get(mk, [])
        avg_pct = round(sum(bucket) / len(bucket), 1) if bucket else 0.0
        points.append(
            MonthlyProgressPoint(
                month=label,
                entries=entry_counts.get(mk, 0),
                completed=completed_counts.get(mk, 0),
                avg_progress_pct=avg_pct,
            )
        )
    return points


def _build_category_performance(active_trackers: list[Tracker]) -> list[CategoryPerformancePoint]:
    buckets: dict[str | None, dict] = {}
    for t in active_trackers:
        cid = str(t.category.id) if t.category else None
        if cid not in buckets:
            buckets[cid] = {
                "category_id": cid,
                "name": t.category.name if t.category else "Uncategorized",
                "color": t.category.color if t.category else "slate",
                "total": 0,
                "completed": 0,
                "pct_sum": 0.0,
            }
        b = buckets[cid]
        b["total"] += 1
        if t.status == "completed":
            b["completed"] += 1
        b["pct_sum"] += float(t.progress_pct)

    result = [
        CategoryPerformancePoint(
            category_id=b["category_id"],
            name=b["name"],
            color=b["color"],
            total=b["total"],
            completed=b["completed"],
            avg_progress_pct=round(b["pct_sum"] / b["total"], 1) if b["total"] else 0.0,
            completion_pct=round((b["completed"] / b["total"]) * 100.0, 1) if b["total"] else 0.0,
        )
        for b in buckets.values()
    ]
    result.sort(key=lambda x: (-x.total, x.name.lower()))
    return result


class AnalyticsService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TrackerRepository(db)
        self.cache = get_cache()

    def _load_entries(self, user_id: UUID, since: date) -> list[ProgressEntry]:
        stmt = (
            select(ProgressEntry)
            .where(ProgressEntry.user_id == user_id, ProgressEntry.entry_date >= since)
            .order_by(ProgressEntry.entry_date.asc(), ProgressEntry.logged_at.asc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def _load_entry_dates(self, user_id: UUID) -> set[date]:
        stmt = select(ProgressEntry.entry_date).where(ProgressEntry.user_id == user_id).distinct()
        return set(self.db.execute(stmt).scalars().all())

    def get_dashboard(self, user_id: UUID) -> DashboardResponse:
        cache_key = f"cadence:analytics:{user_id}:dashboard"
        cached = self.cache.get_json(cache_key)
        if cached is not None:
            return DashboardResponse.model_validate(cached)

        now = _utcnow()
        today = now.date()
        all_trackers = self.repo.list_all_for_user(user_id)
        active = [t for t in all_trackers if not t.is_archived]
        archived = [t for t in all_trackers if t.is_archived]

        completed = [t for t in active if t.status == "completed"]
        pending = [t for t in active if t.status != "completed"]
        in_progress = [t for t in active if t.status == "in_progress"]
        overdue = [
            t for t in active if t.due_date is not None and t.due_date < now and t.status != "completed"
        ]

        total_count = len(active)
        completion_pct = round((len(completed) / total_count) * 100.0, 1) if total_count else 0.0
        avg_progress_pct = (
            round(sum(float(t.progress_pct) for t in active) / total_count, 1) if total_count else 0.0
        )

        six_months_ago = today - timedelta(days=185)
        entries = self._load_entries(user_id, six_months_ago)
        all_entry_dates = self._load_entry_dates(user_id)
        active_streak, _ = _compute_streaks(all_entry_dates, today)

        seven_days_ago = today - timedelta(days=6)
        thirty_days_ago = today - timedelta(days=29)
        entries_7d = [e for e in entries if e.entry_date >= seven_days_ago]
        entries_30d = [e for e in entries if e.entry_date >= thirty_days_ago]

        daily_entry_map: dict[date, list[ProgressEntry]] = defaultdict(list)
        for e in entries_7d:
            daily_entry_map[e.entry_date].append(e)

        completed_day_map: dict[date, int] = defaultdict(int)
        for t in all_trackers:
            if t.completed_at and t.completed_at.date() >= seven_days_ago:
                completed_day_map[t.completed_at.date()] += 1

        weekly_activity: list[DailyActivityPoint] = []
        for offset in range(6, -1, -1):
            d = today - timedelta(days=offset)
            day_entries = daily_entry_map.get(d, [])
            weekly_activity.append(
                DailyActivityPoint(
                    date=d.isoformat(),
                    label=d.strftime("%a"),
                    entries=len(day_entries),
                    completed=completed_day_map.get(d, 0),
                    delta_sum=round(sum(float(e.delta_value) for e in day_entries), 2),
                )
            )

        upcoming_raw = sorted(
            [t for t in pending if t.due_date is not None],
            key=lambda t: t.due_date,  # type: ignore[arg-type, return-value]
        )[:6]
        entry_counts = self.repo.count_progress_entries_map([t.id for t in upcoming_raw])
        upcoming_deadlines = [
            serialize_tracker(t, progress_entry_count=entry_counts.get(t.id, 0)) for t in upcoming_raw
        ]

        recent_stmt = (
            select(ActivityLog)
            .where(ActivityLog.user_id == user_id)
            .order_by(desc(ActivityLog.created_at))
            .limit(8)
        )
        recent_rows = list(self.db.execute(recent_stmt).scalars().all())
        recent_activity = [
            ActivityLogResponse(
                id=a.id,
                tracker_id=a.tracker_id,
                action=a.action,
                entity_type=a.entity_type,
                entity_id=a.entity_id,
                summary=a.summary,
                metadata_json=a.metadata_json,
                created_at=a.created_at,
            )
            for a in recent_rows
        ]

        resp = DashboardResponse(
            kpis=DashboardKPIs(
                total_trackers=total_count,
                completed_trackers=len(completed),
                pending_trackers=len(pending),
                in_progress_trackers=len(in_progress),
                overdue_trackers=len(overdue),
                archived_trackers=len(archived),
                completion_pct=completion_pct,
                average_progress_pct=avg_progress_pct,
                entries_last_7_days=len(entries_7d),
                entries_last_30_days=len(entries_30d),
                active_streak_days=active_streak,
            ),
            weekly_activity=weekly_activity,
            monthly_progress=_build_monthly_points(entries, all_trackers, today, months=6),
            category_breakdown=_build_category_performance(active),
            upcoming_deadlines=upcoming_deadlines,
            recent_activity=recent_activity,
        )
        self.cache.set_json(cache_key, resp.model_dump(mode="json"), ttl_seconds=45)
        return resp

    def get_analytics(
        self, user_id: UUID, *, range_key: Literal["7d", "30d", "90d", "1y"] = "30d"
    ) -> AnalyticsResponse:
        cache_key = f"cadence:analytics:{user_id}:range:{range_key}"
        cached = self.cache.get_json(cache_key)
        if cached is not None:
            return AnalyticsResponse.model_validate(cached)

        now = _utcnow()
        today = now.date()
        days_map = {"7d": 7, "30d": 30, "90d": 90, "1y": 365}
        days = days_map[range_key]
        range_start = today - timedelta(days=days - 1)
        comparison_start = today - timedelta(days=365)

        all_trackers = self.repo.list_all_for_user(user_id)
        active = [t for t in all_trackers if not t.is_archived]
        entries_all = self._load_entries(user_id, min(range_start, comparison_start))
        entries_in_range = [e for e in entries_all if e.entry_date >= range_start]
        all_entry_dates = self._load_entry_dates(user_id)
        active_streak, longest_streak = _compute_streaks(all_entry_dates, today)

        # Daily / Bucketed completion trend
        day_entries_map: dict[date, list[ProgressEntry]] = defaultdict(list)
        for e in entries_in_range:
            day_entries_map[e.entry_date].append(e)

        completed_day_map: dict[date, int] = defaultdict(int)
        total_completed_in_range = 0
        for t in all_trackers:
            if t.completed_at:
                cd = t.completed_at.date()
                completed_day_map[cd] += 1
                if cd >= range_start:
                    total_completed_in_range += 1

        completion_trend: list[DailyActivityPoint] = []
        if range_key == "1y":
            # Aggregate weekly buckets for legible 1y charts
            for w in range(51, -1, -1):
                end_d = today - timedelta(days=w * 7)
                start_d = end_d - timedelta(days=6)
                bucket_entries = [e for e in entries_in_range if start_d <= e.entry_date <= end_d]
                bucket_comp = sum(
                    completed_day_map.get(start_d + timedelta(days=i), 0) for i in range(7)
                )
                completion_trend.append(
                    DailyActivityPoint(
                        date=end_d.isoformat(),
                        label=end_d.strftime("%b %d"),
                        entries=len(bucket_entries),
                        completed=bucket_comp,
                        delta_sum=round(sum(float(e.delta_value) for e in bucket_entries), 2),
                    )
                )
        else:
            for offset in range(days - 1, -1, -1):
                d = today - timedelta(days=offset)
                day_entries = day_entries_map.get(d, [])
                completion_trend.append(
                    DailyActivityPoint(
                        date=d.isoformat(),
                        label=d.strftime("%a" if days == 7 else "%b %d"),
                        entries=len(day_entries),
                        completed=completed_day_map.get(d, 0),
                        delta_sum=round(sum(float(e.delta_value) for e in day_entries), 2),
                    )
                )

        # Status & priority distributions (active trackers)
        status_labels = [
            ("not_started", "Not started"),
            ("in_progress", "In progress"),
            ("paused", "Paused"),
            ("completed", "Completed"),
        ]
        status_counts: dict[str, int] = defaultdict(int)
        priority_counts: dict[str, int] = defaultdict(int)
        for t in active:
            status_counts[t.status] += 1
            priority_counts[t.priority] += 1

        status_distribution = [
            StatusDistributionPoint(status=k, label=label, count=status_counts.get(k, 0))
            for k, label in status_labels
        ]
        priority_labels = [
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("urgent", "Urgent"),
        ]
        priority_distribution = [
            PriorityDistributionPoint(priority=k, label=label, count=priority_counts.get(k, 0))
            for k, label in priority_labels
        ]

        # Weekday productivity pattern
        weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        wd_counts = [0] * 7
        for e in entries_in_range:
            wd_counts[e.entry_date.weekday()] += 1
        total_range_entries = len(entries_in_range)
        weekday_patterns = [
            WeekdayPatternPoint(
                weekday=weekday_names[i],
                entries=wd_counts[i],
                percentage=round((wd_counts[i] / total_range_entries) * 100.0, 1)
                if total_range_entries
                else 0.0,
            )
            for i in range(7)
        ]

        # Weekly comparison (last 7d vs preceding 7d)
        w_cur_start = today - timedelta(days=6)
        w_prev_start = today - timedelta(days=13)
        w_prev_end = today - timedelta(days=7)
        w_cur_entries = sum(1 for e in entries_all if e.entry_date >= w_cur_start)
        w_prev_entries = sum(1 for e in entries_all if w_prev_start <= e.entry_date <= w_prev_end)
        w_cur_comp = sum(1 for t in all_trackers if t.completed_at and t.completed_at.date() >= w_cur_start)
        w_prev_comp = sum(
            1
            for t in all_trackers
            if t.completed_at and w_prev_start <= t.completed_at.date() <= w_prev_end
        )

        # Monthly comparison (last 30d vs preceding 30d)
        m_cur_start = today - timedelta(days=29)
        m_prev_start = today - timedelta(days=59)
        m_prev_end = today - timedelta(days=30)
        m_cur_entries = sum(1 for e in entries_all if e.entry_date >= m_cur_start)
        m_prev_entries = sum(1 for e in entries_all if m_prev_start <= e.entry_date <= m_prev_end)
        m_cur_comp = sum(1 for t in all_trackers if t.completed_at and t.completed_at.date() >= m_cur_start)
        m_prev_comp = sum(
            1
            for t in all_trackers
            if t.completed_at and m_prev_start <= t.completed_at.date() <= m_prev_end
        )

        resp = AnalyticsResponse(
            range=range_key,
            total_entries_in_range=total_range_entries,
            total_completed_in_range=total_completed_in_range,
            avg_daily_entries=round(total_range_entries / days, 2),
            active_streak_days=active_streak,
            longest_streak_days=longest_streak,
            completion_trend=completion_trend,
            status_distribution=status_distribution,
            priority_distribution=priority_distribution,
            weekday_patterns=weekday_patterns,
            weekly_comparison=PeriodComparison(
                current_label="Last 7 days",
                previous_label="Prior 7 days",
                current_entries=w_cur_entries,
                previous_entries=w_prev_entries,
                entries_change_pct=_pct_change(w_cur_entries, w_prev_entries),
                current_completed=w_cur_comp,
                previous_completed=w_prev_comp,
                completed_change_pct=_pct_change(w_cur_comp, w_prev_comp),
            ),
            monthly_comparison=PeriodComparison(
                current_label="Last 30 days",
                previous_label="Prior 30 days",
                current_entries=m_cur_entries,
                previous_entries=m_prev_entries,
                entries_change_pct=_pct_change(m_cur_entries, m_prev_entries),
                current_completed=m_cur_comp,
                previous_completed=m_prev_comp,
                completed_change_pct=_pct_change(m_cur_comp, m_prev_comp),
            ),
            category_performance=_build_category_performance(active),
            monthly_progress=_build_monthly_points(entries_all, all_trackers, today, months=6),
            generated_at=now,
        )
        self.cache.set_json(cache_key, resp.model_dump(mode="json"), ttl_seconds=60)
        return resp
