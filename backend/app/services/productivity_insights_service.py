"""Global command-palette search and extended cross-module productivity analytics."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.timezone_utils import ensure_utc, local_day_bounds_utc, safe_zone, user_today
from app.models.calendar import CalendarEvent
from app.models.goal import Goal
from app.models.habit import Habit
from app.models.project import Project
from app.models.task import Task
from app.models.tracker import Tracker, TrackerCategory
from app.models.user import User
from app.schemas.productivity import (
    ExtendedAnalyticsResponse,
    GlobalSearchResponse,
    ProductivityScoreBreakdown,
    SearchResultItem,
)
from app.services.calendar_planner_focus_service import FocusService
from app.services.habit_goal_service import HabitService


class GlobalSearchService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def search(self, user_id: UUID, q: str, *, limit_per_type: int = 5) -> GlobalSearchResponse:
        term = q.strip()
        if not term:
            return GlobalSearchResponse(query=q, results=[])
        pat = f"%{term}%"
        results: list[SearchResultItem] = []

        for t in self.db.execute(
            select(Task)
            .where(Task.user_id == user_id, Task.deleted_at.is_(None), or_(Task.title.ilike(pat), Task.description.ilike(pat)))
            .limit(limit_per_type)
        ).scalars():
            results.append(
                SearchResultItem(
                    entity_type="task",
                    id=t.id,
                    title=t.title,
                    subtitle=f"Task · {t.status.replace('_', ' ')}",
                    href=f"/tasks?task={t.id}",
                    status=t.status,
                )
            )

        for p in self.db.execute(
            select(Project)
            .where(Project.user_id == user_id, Project.deleted_at.is_(None), or_(Project.name.ilike(pat), Project.description.ilike(pat)))
            .limit(limit_per_type)
        ).scalars():
            results.append(
                SearchResultItem(
                    entity_type="project",
                    id=p.id,
                    title=p.name,
                    subtitle=f"Project · {p.status.replace('_', ' ')}",
                    href=f"/projects/{p.id}",
                    color=p.color,  # type: ignore[arg-type]
                    status=p.status,
                )
            )

        for h in self.db.execute(
            select(Habit)
            .where(Habit.user_id == user_id, Habit.deleted_at.is_(None), or_(Habit.name.ilike(pat), Habit.description.ilike(pat)))
            .limit(limit_per_type)
        ).scalars():
            results.append(
                SearchResultItem(
                    entity_type="habit",
                    id=h.id,
                    title=h.name,
                    subtitle=f"Habit · {h.frequency_type.replace('_', ' ')}",
                    href=f"/habits/{h.id}",
                    color=h.color,  # type: ignore[arg-type]
                )
            )

        for g in self.db.execute(
            select(Goal)
            .where(Goal.user_id == user_id, Goal.deleted_at.is_(None), or_(Goal.title.ilike(pat), Goal.description.ilike(pat)))
            .limit(limit_per_type)
        ).scalars():
            results.append(
                SearchResultItem(
                    entity_type="goal",
                    id=g.id,
                    title=g.title,
                    subtitle=f"Goal · {float(g.progress_pct):.0f}%",
                    href="/goals",
                    status=g.status,
                )
            )

        for tr in self.db.execute(
            select(Tracker)
            .where(Tracker.user_id == user_id, Tracker.deleted_at.is_(None), or_(Tracker.title.ilike(pat), Tracker.description.ilike(pat)))
            .limit(limit_per_type)
        ).scalars():
            results.append(
                SearchResultItem(
                    entity_type="tracker",
                    id=tr.id,
                    title=tr.title,
                    subtitle=f"Tracker · {float(tr.progress_pct):.0f}%",
                    href=f"/trackers/{tr.id}",
                    status=tr.status,
                )
            )

        for ev in self.db.execute(
            select(CalendarEvent)
            .where(CalendarEvent.user_id == user_id, CalendarEvent.deleted_at.is_(None), or_(CalendarEvent.title.ilike(pat), CalendarEvent.description.ilike(pat)))
            .limit(limit_per_type)
        ).scalars():
            results.append(
                SearchResultItem(
                    entity_type="event",
                    id=ev.id,
                    title=ev.title,
                    subtitle=f"Event · {ev.start_at.strftime('%b %d')}",
                    href="/calendar",
                    color=ev.color,  # type: ignore[arg-type]
                )
            )

        return GlobalSearchResponse(query=term, results=results)


class ExtendedAnalyticsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_overview(
        self, user: User, *, date_from: date | None = None, date_to: date | None = None
    ) -> ExtendedAnalyticsResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        tz = safe_zone(tz_name)
        today = user_today(tz_name)
        d_to = date_to or today
        d_from = date_from or (d_to - timedelta(days=29))
        if d_from > d_to:
            d_from, d_to = d_to, d_from
        span_days = max(1, (d_to - d_from).days + 1)
        start_utc, _ = local_day_bounds_utc(d_from, tz_name)
        _, end_utc = local_day_bounds_utc(d_to, tz_name)

        # --- Tasks ---
        tasks = list(
            self.db.execute(select(Task).where(Task.user_id == user.id, Task.deleted_at.is_(None))).scalars().all()
        )
        cats = dict(
            self.db.execute(
                select(TrackerCategory.id, TrackerCategory.name).where(TrackerCategory.user_id == user.id)
            ).all()
        )
        completed_by_day: dict[date, int] = defaultdict(int)
        overdue_by_day: dict[date, int] = defaultdict(int)
        priority_counts: dict[str, int] = defaultdict(int)
        category_counts: dict[str, int] = defaultdict(int)
        total_completed = 0
        for t in tasks:
            priority_counts[t.priority] += 1
            cname = cats.get(t.category_id, "Uncategorized") if t.category_id else "Uncategorized"
            category_counts[cname] += 1
            if t.status == "done" and t.completed_at:
                cd = ensure_utc(t.completed_at).astimezone(tz).date()  # type: ignore[union-attr]
                if d_from <= cd <= d_to:
                    completed_by_day[cd] += 1
                    total_completed += 1
            elif t.due_at:
                dd = ensure_utc(t.due_at).astimezone(tz).date()  # type: ignore[union-attr]
                if d_from <= dd <= min(d_to, today):
                    overdue_by_day[dd] += 1

        step = 1 if span_days <= 45 else max(1, span_days // 30)
        task_series = []
        cur = d_from
        while cur <= d_to:
            bucket_end = min(d_to, cur + timedelta(days=step - 1))
            comp = sum(completed_by_day.get(cur + timedelta(days=i), 0) for i in range((bucket_end - cur).days + 1))
            ov = sum(overdue_by_day.get(cur + timedelta(days=i), 0) for i in range((bucket_end - cur).days + 1))
            task_series.append({"date": cur.isoformat(), "label": cur.strftime("%b %d"), "completed": comp, "overdue": ov})
            cur = bucket_end + timedelta(days=1)

        task_done_all = sum(1 for t in tasks if t.status == "done")
        task_completion_rate = round((task_done_all / len(tasks)) * 100.0, 1) if tasks else 0.0

        # --- Habits ---
        habits = HabitService(self.db).list_habits(user, include_paused=False)
        habit_avg_consistency = round(sum(h.completion_pct_30d for h in habits) / len(habits), 1) if habits else 0.0
        best_habits = sorted(
            [
                {
                    "id": str(h.id),
                    "name": h.name,
                    "color": h.color,
                    "completion_pct_30d": h.completion_pct_30d,
                    "current_streak": h.current_streak,
                    "longest_streak": h.longest_streak,
                }
                for h in habits
            ],
            key=lambda x: (-x["completion_pct_30d"], -x["current_streak"]),
        )[:8]
        weekly_habit_consistency = []
        for idx in range(6, -1, -1):
            d = today - timedelta(days=idx)
            d_iso = d.isoformat()
            sched = done = 0
            for h in habits:
                for wd in h.week_days:
                    if wd["date"] == d_iso and wd["scheduled"]:
                        sched += 1
                        if wd["completed"]:
                            done += 1
            weekly_habit_consistency.append(
                {
                    "label": d.strftime("%a"),
                    "date": d_iso,
                    "pct": round((done / sched) * 100.0, 1) if sched else 0.0,
                    "completed": done,
                    "scheduled": sched,
                }
            )

        # --- Focus ---
        focus_data = FocusService(self.db).analytics(user, days=min(span_days, 90))
        daily_target = user.preferences.daily_focus_target_minutes if user.preferences else 120
        avg_daily_focus = focus_data.monthly_minutes / 30.0 if span_days >= 30 else focus_data.weekly_minutes / 7.0
        focus_score = min(100.0, round((avg_daily_focus / max(1, daily_target)) * 100.0, 1)) if focus_data.total_sessions > 0 else 0.0

        # --- Goals ---
        goals = list(
            self.db.execute(
                select(Goal)
                .options(selectinload(Goal.milestones))
                .where(Goal.user_id == user.id, Goal.deleted_at.is_(None))
            )
            .unique()
            .scalars()
            .all()
        )
        goal_completed = sum(1 for g in goals if g.status == "completed")
        goal_active = sum(1 for g in goals if g.status in ("not_started", "in_progress", "paused"))
        goal_avg_pct = round(sum(float(g.progress_pct) for g in goals) / len(goals), 1) if goals else 0.0
        ms_total = sum(len(g.milestones) for g in goals)
        ms_done = sum(sum(1 for m in g.milestones if m.is_completed) for g in goals)

        # --- Transparent Productivity Score (0-100) ---
        task_score = task_completion_rate
        habit_score = habit_avg_consistency
        goal_score = goal_avg_pct
        w_t, w_h, w_f, w_g = 0.40, 0.30, 0.20, 0.10
        weighted = round(
            (task_score * w_t) + (habit_score * w_h) + (focus_score * w_f) + (goal_score * w_g), 1
        )
        explanation = (
            f"Weighted sum from live records: Task completion ({task_score:.0f}% × 40%) + "
            f"Habit 30d consistency ({habit_score:.0f}% × 30%) + "
            f"Focus vs {daily_target}m/day target ({focus_score:.0f}% × 20%) + "
            f"Goal progress ({goal_score:.0f}% × 10%)."
        )

        return ExtendedAnalyticsResponse(
            date_from=d_from,
            date_to=d_to,
            productivity_score=ProductivityScoreBreakdown(
                score=weighted,
                task_score=task_score,
                task_weight=w_t,
                habit_score=habit_score,
                habit_weight=w_h,
                focus_score=focus_score,
                focus_weight=w_f,
                goal_score=goal_score,
                goal_weight=w_g,
                explanation=explanation,
            ),
            task_analytics={
                "total": len(tasks),
                "completed_total": task_done_all,
                "completed_in_range": total_completed,
                "completion_rate_pct": task_completion_rate,
                "series": task_series,
                "priority_distribution": [
                    {"priority": p, "label": p.capitalize(), "count": priority_counts.get(p, 0)}
                    for p in ("low", "medium", "high", "urgent")
                ],
                "category_distribution": [
                    {"name": k, "count": v} for k, v in sorted(category_counts.items(), key=lambda x: -x[1])
                ],
            },
            habit_analytics={
                "total_active": len(habits),
                "avg_consistency_30d": habit_avg_consistency,
                "weekly_consistency": weekly_habit_consistency,
                "best_habits": best_habits,
            },
            focus_analytics=focus_data,
            goal_analytics={
                "total": len(goals),
                "active": goal_active,
                "completed": goal_completed,
                "avg_progress_pct": goal_avg_pct,
                "milestones_total": ms_total,
                "milestones_completed": ms_done,
                "milestone_completion_pct": round((ms_done / ms_total) * 100.0, 1) if ms_total else 0.0,
                "goals": [
                    {"title": g.title, "progress_pct": float(g.progress_pct), "status": g.status}
                    for g in goals[:10]
                ],
            },
        )
