"""Habits (schedule-aware streaks, heatmap, weekly reports) and Goals (milestones, linked tasks/habits)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, NotFoundError
from app.core.timezone_utils import (
    compute_habit_streaks,
    ensure_utc,
    is_habit_scheduled_on,
    user_today,
)
from app.models.goal import (
    Goal,
    GoalHabitLink,
    GoalMilestone,
    GoalProgressEntry,
    GoalTaskLink,
)
from app.models.habit import Habit, HabitLog
from app.models.task import Task
from app.models.tracker import TrackerCategory
from app.models.user import User
from app.schemas.productivity import (
    GoalCreateRequest,
    GoalMilestoneCreateRequest,
    GoalMilestoneResponse,
    GoalMilestoneUpdateRequest,
    GoalProgressCreateRequest,
    GoalProgressEntryResponse,
    GoalResponse,
    GoalUpdateRequest,
    HabitCreateRequest,
    HabitDetailResponse,
    HabitLogRequest,
    HabitLogResponse,
    HabitResponse,
    HabitUpdateRequest,
    TaskDependencyRef,
)
from app.services.engagement_service import EngagementService


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _compute_pct(current: Decimal, target: Decimal) -> Decimal:
    if target <= 0:
        return Decimal("0.00")
    pct = max(Decimal("0.00"), min(Decimal("100.00"), (current / target) * Decimal("100")))
    return pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class HabitService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.eng = EngagementService(db)

    def _get_orm(self, user_id: UUID, habit_id: UUID) -> Habit:
        h = (
            self.db.execute(
                select(Habit)
                .options(selectinload(Habit.logs))
                .where(Habit.id == habit_id, Habit.user_id == user_id, Habit.deleted_at.is_(None))
            )
            .unique()
            .scalar_one_or_none()
        )
        if h is None:
            raise NotFoundError("Habit not found.")
        return h

    def _serialize(self, h: Habit, today: date) -> HabitResponse:
        logs_by_date = {log.log_date: log for log in h.logs}
        completed_dates = {d for d, log in logs_by_date.items() if log.completed}
        freeze_dates = {d for d, log in logs_by_date.items() if log.is_freeze}
        cur, longest, pct_30d = compute_habit_streaks(
            completed_dates=completed_dates,
            habit_start=h.start_date,
            today=today,
            frequency_type=h.frequency_type,
            interval_days=h.interval_days,
            target_weekdays=list(h.target_weekdays_json or []),
            rest_weekdays=list(h.rest_weekdays_json or []),
            freeze_dates=freeze_dates,
        )
        scheduled_today = (not h.is_paused) and is_habit_scheduled_on(
            check_date=today,
            habit_start=h.start_date,
            frequency_type=h.frequency_type,
            interval_days=h.interval_days,
            target_weekdays=list(h.target_weekdays_json or []),
            rest_weekdays=list(h.rest_weekdays_json or []),
        )
        today_log = logs_by_date.get(today)
        week_days = []
        for offset in range(6, -1, -1):
            d = today - timedelta(days=offset)
            lg = logs_by_date.get(d)
            sched = is_habit_scheduled_on(
                check_date=d,
                habit_start=h.start_date,
                frequency_type=h.frequency_type,
                interval_days=h.interval_days,
                target_weekdays=list(h.target_weekdays_json or []),
                rest_weekdays=list(h.rest_weekdays_json or []),
            )
            week_days.append(
                {
                    "date": d.isoformat(),
                    "label": d.strftime("%a"),
                    "scheduled": sched,
                    "completed": bool(lg and lg.completed),
                    "is_freeze": bool(lg and lg.is_freeze),
                    "value": float(lg.value) if lg else 0.0,
                }
            )
        return HabitResponse(
            id=h.id,
            name=h.name,
            description=h.description,
            color=h.color,  # type: ignore[arg-type]
            tracking_type=h.tracking_type,  # type: ignore[arg-type]
            target_value=float(h.target_value),
            unit_label=h.unit_label,
            frequency_type=h.frequency_type,  # type: ignore[arg-type]
            interval_days=h.interval_days,
            target_weekdays=list(h.target_weekdays_json or []),
            rest_weekdays=list(h.rest_weekdays_json or []),
            reminder_time=h.reminder_time,
            start_date=h.start_date,
            is_paused=h.is_paused,
            current_streak=cur,
            longest_streak=longest,
            completion_pct_30d=pct_30d,
            scheduled_today=scheduled_today,
            completed_today=bool(today_log and today_log.completed),
            frozen_today=bool(today_log and today_log.is_freeze),
            today_value=float(today_log.value) if today_log else 0.0,
            week_days=week_days,
            created_at=h.created_at,
        )

    def list_habits(self, user: User, *, include_paused: bool = True) -> list[HabitResponse]:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        conds = [Habit.user_id == user.id, Habit.deleted_at.is_(None)]
        if not include_paused:
            conds.append(Habit.is_paused.is_(False))
        rows = list(
            self.db.execute(
                select(Habit).options(selectinload(Habit.logs)).where(*conds).order_by(Habit.created_at.asc())
            )
            .unique()
            .scalars()
            .all()
        )
        return [self._serialize(h, today) for h in rows]

    def get_habit_detail(self, user: User, habit_id: UUID, *, days: int = 90) -> HabitDetailResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        h = self._get_orm(user.id, habit_id)
        base = self._serialize(h, today)
        logs_by_date = {log.log_date: log for log in h.logs}

        heatmap = []
        for offset in range(min(days, 365) - 1, -1, -1):
            d = today - timedelta(days=offset)
            lg = logs_by_date.get(d)
            sched = is_habit_scheduled_on(
                check_date=d,
                habit_start=h.start_date,
                frequency_type=h.frequency_type,
                interval_days=h.interval_days,
                target_weekdays=list(h.target_weekdays_json or []),
                rest_weekdays=list(h.rest_weekdays_json or []),
            )
            heatmap.append(
                {
                    "date": d.isoformat(),
                    "scheduled": sched,
                    "completed": bool(lg and lg.completed),
                    "is_freeze": bool(lg and lg.is_freeze),
                    "value": float(lg.value) if lg else 0.0,
                }
            )

        # Weekly report (last 8 weeks)
        weekly_report = []
        cur_monday = today - timedelta(days=today.weekday())
        for w in range(7, -1, -1):
            w_start = cur_monday - timedelta(weeks=w)
            scheduled = 0
            done = 0
            total_val = 0.0
            for i in range(7):
                d = w_start + timedelta(days=i)
                if d > today:
                    continue
                if is_habit_scheduled_on(
                    check_date=d,
                    habit_start=h.start_date,
                    frequency_type=h.frequency_type,
                    interval_days=h.interval_days,
                    target_weekdays=list(h.target_weekdays_json or []),
                    rest_weekdays=list(h.rest_weekdays_json or []),
                ):
                    scheduled += 1
                    lg = logs_by_date.get(d)
                    if lg and lg.completed:
                        done += 1
                        total_val += float(lg.value)
            weekly_report.append(
                {
                    "week": w_start.strftime("%b %d"),
                    "scheduled": scheduled,
                    "completed": done,
                    "pct": round((done / scheduled) * 100.0, 1) if scheduled else 0.0,
                    "value_sum": round(total_val, 2),
                }
            )

        sorted_logs = sorted(h.logs, key=lambda x: x.log_date, reverse=True)[:120]
        return HabitDetailResponse(
            **base.model_dump(),
            logs=[
                HabitLogResponse(
                    id=lg.id,
                    habit_id=lg.habit_id,
                    log_date=lg.log_date,
                    value=float(lg.value),
                    completed=lg.completed,
                    is_freeze=lg.is_freeze,
                    note=lg.note,
                    logged_at=lg.logged_at,
                )
                for lg in sorted_logs
            ],
            heatmap=heatmap,
            weekly_report=weekly_report,
        )

    def create_habit(self, user: User, payload: HabitCreateRequest) -> HabitResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        target_val = Decimal("1.00") if payload.tracking_type == "boolean" else payload.target_value
        h = Habit(
            user_id=user.id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            color=payload.color,
            tracking_type=payload.tracking_type,
            target_value=target_val,
            unit_label=payload.unit_label.strip() if payload.unit_label else None,
            frequency_type=payload.frequency_type,
            interval_days=payload.interval_days,
            target_weekdays_json=sorted(set(d for d in payload.target_weekdays if 0 <= d <= 6)),
            rest_weekdays_json=sorted(set(d for d in payload.rest_weekdays if 0 <= d <= 6)),
            reminder_time=payload.reminder_time,
            start_date=payload.start_date or today,
        )
        self.db.add(h)
        self.db.flush()
        self.eng.log_activity(
            user_id=user.id,
            action="habit.created",
            entity_type="habit",
            entity_id=h.id,
            summary=f'Created habit "{h.name}".',
        )
        self.db.commit()
        return self._serialize(self._get_orm(user.id, h.id), today)

    def update_habit(self, user: User, habit_id: UUID, payload: HabitUpdateRequest) -> HabitResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        h = self._get_orm(user.id, habit_id)
        if payload.name is not None:
            h.name = payload.name.strip()
        if payload.description is not None:
            h.description = payload.description.strip() or None
        if payload.color is not None:
            h.color = payload.color
        if payload.tracking_type is not None:
            h.tracking_type = payload.tracking_type
            if payload.tracking_type == "boolean":
                h.target_value = Decimal("1.00")
        if payload.target_value is not None and h.tracking_type != "boolean":
            h.target_value = payload.target_value
        if payload.unit_label is not None:
            h.unit_label = payload.unit_label.strip() or None
        if payload.frequency_type is not None:
            h.frequency_type = payload.frequency_type
        if payload.interval_days is not None:
            h.interval_days = payload.interval_days
        if payload.target_weekdays is not None:
            h.target_weekdays_json = sorted(set(d for d in payload.target_weekdays if 0 <= d <= 6))
        if payload.rest_weekdays is not None:
            h.rest_weekdays_json = sorted(set(d for d in payload.rest_weekdays if 0 <= d <= 6))
        if payload.clear_reminder:
            h.reminder_time = None
        elif payload.reminder_time is not None:
            h.reminder_time = payload.reminder_time
        if payload.is_paused is not None:
            h.is_paused = payload.is_paused
            h.paused_at = _utcnow() if payload.is_paused else None
        # NOTE: existing habit_logs rows are intentionally NEVER modified when schedule changes.
        self.db.commit()
        return self._serialize(self._get_orm(user.id, h.id), today)

    def log_habit(self, user: User, habit_id: UUID, payload: HabitLogRequest) -> HabitResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        target_date = payload.log_date or today
        h = self._get_orm(user.id, habit_id)

        existing = self.db.execute(
            select(HabitLog).where(
                HabitLog.habit_id == h.id, HabitLog.user_id == user.id, HabitLog.log_date == target_date
            )
        ).scalar_one_or_none()

        is_completed = (
            False
            if payload.is_freeze
            else (
                payload.completed
                if payload.completed is not None
                else (payload.value >= h.target_value)
            )
        )
        if existing:
            existing.value = Decimal("0.00") if payload.is_freeze else payload.value
            existing.completed = is_completed
            existing.is_freeze = payload.is_freeze
            if payload.note is not None:
                existing.note = payload.note.strip() or None
            existing.logged_at = _utcnow()
        else:
            self.db.add(
                HabitLog(
                    user_id=user.id,
                    habit_id=h.id,
                    log_date=target_date,
                    value=Decimal("0.00") if payload.is_freeze else payload.value,
                    completed=is_completed,
                    is_freeze=payload.is_freeze,
                    note=payload.note.strip() if payload.note else None,
                    logged_at=_utcnow(),
                )
            )
        label = "Froze streak for" if payload.is_freeze else ("Completed" if is_completed else "Logged")
        self.eng.log_activity(
            user_id=user.id,
            action="habit.logged",
            entity_type="habit",
            entity_id=h.id,
            summary=f'{label} habit "{h.name}" for {target_date.isoformat()}.',
        )
        self.db.commit()
        self.db.expire_all()
        return self._serialize(self._get_orm(user.id, h.id), today)

    def delete_habit(self, user: User, habit_id: UUID) -> None:
        h = self._get_orm(user.id, habit_id)
        h.deleted_at = _utcnow()
        self.db.commit()


class GoalService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.eng = EngagementService(db)

    def _get_orm(self, user_id: UUID, goal_id: UUID) -> Goal:
        g = (
            self.db.execute(
                select(Goal)
                .options(
                    selectinload(Goal.milestones),
                    selectinload(Goal.progress_entries),
                    selectinload(Goal.task_links),
                    selectinload(Goal.habit_links),
                )
                .where(Goal.id == goal_id, Goal.user_id == user_id, Goal.deleted_at.is_(None))
            )
            .unique()
            .scalar_one_or_none()
        )
        if g is None:
            raise NotFoundError("Goal not found.")
        return g

    def _validate_links(
        self,
        user_id: UUID,
        *,
        category_id: UUID | None = None,
        task_ids: list[UUID] | None = None,
        habit_ids: list[UUID] | None = None,
    ) -> None:
        if category_id is not None:
            ok = self.db.execute(
                select(TrackerCategory.id).where(
                    TrackerCategory.id == category_id, TrackerCategory.user_id == user_id
                )
            ).scalar_one_or_none()
            if ok is None:
                raise BadRequestError("Category does not exist.", code="invalid_category")
        if task_ids:
            found = set(
                self.db.execute(
                    select(Task.id).where(Task.user_id == user_id, Task.deleted_at.is_(None), Task.id.in_(task_ids))
                )
                .scalars()
                .all()
            )
            if len(found) != len(set(task_ids)):
                raise BadRequestError("One or more linked tasks do not exist.", code="invalid_task")
        if habit_ids:
            found = set(
                self.db.execute(
                    select(Habit.id).where(Habit.user_id == user_id, Habit.deleted_at.is_(None), Habit.id.in_(habit_ids))
                )
                .scalars()
                .all()
            )
            if len(found) != len(set(habit_ids)):
                raise BadRequestError("One or more linked habits do not exist.", code="invalid_habit")

    def _serialize_batch(self, user_id: UUID, goals: list[Goal]) -> list[GoalResponse]:
        if not goals:
            return []
        cids = {g.category_id for g in goals if g.category_id}
        tids = {tl.task_id for g in goals for tl in g.task_links}
        hids = {hl.habit_id for g in goals for hl in g.habit_links}

        cats = {}
        if cids:
            for cid, cname, ccolor in self.db.execute(
                select(TrackerCategory.id, TrackerCategory.name, TrackerCategory.color).where(
                    TrackerCategory.user_id == user_id, TrackerCategory.id.in_(cids)
                )
            ).all():
                cats[cid] = (cname, ccolor)

        tasks_map = {}
        if tids:
            for tid, ttitle, tstatus in self.db.execute(
                select(Task.id, Task.title, Task.status).where(
                    Task.user_id == user_id, Task.deleted_at.is_(None), Task.id.in_(tids)
                )
            ).all():
                tasks_map[tid] = TaskDependencyRef(id=tid, title=ttitle, status=tstatus)  # type: ignore[arg-type]

        habits_map = {}
        if hids:
            for hid, hname, hcolor in self.db.execute(
                select(Habit.id, Habit.name, Habit.color).where(
                    Habit.user_id == user_id, Habit.deleted_at.is_(None), Habit.id.in_(hids)
                )
            ).all():
                habits_map[hid] = {"id": str(hid), "name": hname, "color": hcolor}

        now = _utcnow()
        out = []
        for g in goals:
            cat = cats.get(g.category_id) if g.category_id else None
            out.append(
                GoalResponse(
                    id=g.id,
                    title=g.title,
                    description=g.description,
                    category_id=g.category_id,
                    category_name=cat[0] if cat else None,
                    category_color=cat[1] if cat else None,  # type: ignore[arg-type]
                    status=g.status,  # type: ignore[arg-type]
                    priority=g.priority,  # type: ignore[arg-type]
                    unit_label=g.unit_label,
                    target_value=float(g.target_value),
                    current_value=float(g.current_value),
                    progress_pct=float(g.progress_pct),
                    is_overdue=bool(g.due_date and g.due_date < now and g.status != "completed"),
                    start_date=g.start_date,
                    due_date=g.due_date,
                    completed_at=g.completed_at,
                    milestones=[
                        GoalMilestoneResponse(
                            id=m.id,
                            goal_id=m.goal_id,
                            title=m.title,
                            due_date=m.due_date,
                            is_completed=m.is_completed,
                            completed_at=m.completed_at,
                            sort_order=m.sort_order,
                        )
                        for m in g.milestones
                    ],
                    linked_tasks=[tasks_map[tl.task_id] for tl in g.task_links if tl.task_id in tasks_map],
                    linked_habits=[habits_map[hl.habit_id] for hl in g.habit_links if hl.habit_id in habits_map],
                    progress_entries=[
                        GoalProgressEntryResponse(
                            id=e.id,
                            goal_id=e.goal_id,
                            delta_value=float(e.delta_value),
                            recorded_value=float(e.recorded_value),
                            progress_pct=float(e.progress_pct),
                            note=e.note,
                            entry_date=e.entry_date,
                            logged_at=e.logged_at,
                        )
                        for e in sorted(g.progress_entries, key=lambda x: x.logged_at, reverse=True)[:50]
                    ],
                    created_at=g.created_at,
                    updated_at=g.updated_at,
                )
            )
        return out

    def list_goals(self, user_id: UUID) -> list[GoalResponse]:
        rows = list(
            self.db.execute(
                select(Goal)
                .options(
                    selectinload(Goal.milestones),
                    selectinload(Goal.progress_entries),
                    selectinload(Goal.task_links),
                    selectinload(Goal.habit_links),
                )
                .where(Goal.user_id == user_id, Goal.deleted_at.is_(None))
                .order_by(Goal.created_at.desc())
            )
            .unique()
            .scalars()
            .all()
        )
        return self._serialize_batch(user_id, rows)

    def get_goal(self, user_id: UUID, goal_id: UUID) -> GoalResponse:
        return self._serialize_batch(user_id, [self._get_orm(user_id, goal_id)])[0]

    def create_goal(self, user: User, payload: GoalCreateRequest) -> GoalResponse:
        self._validate_links(
            user.id,
            category_id=payload.category_id,
            task_ids=payload.task_ids,
            habit_ids=payload.habit_ids,
        )
        now = _utcnow()
        pct = _compute_pct(payload.current_value, payload.target_value)
        status = "completed" if pct >= 100 else ("in_progress" if payload.current_value > 0 and payload.status == "not_started" else payload.status)
        g = Goal(
            user_id=user.id,
            category_id=payload.category_id,
            title=payload.title.strip(),
            description=payload.description.strip() if payload.description else None,
            status=status,
            priority=payload.priority,
            unit_label=payload.unit_label.strip(),
            target_value=payload.target_value,
            current_value=payload.current_value,
            progress_pct=pct,
            start_date=payload.start_date,
            due_date=ensure_utc(payload.due_date),
            completed_at=now if status == "completed" else None,
        )
        self.db.add(g)
        self.db.flush()

        for tid in dict.fromkeys(payload.task_ids):
            self.db.add(GoalTaskLink(goal_id=g.id, task_id=tid))
        for hid in dict.fromkeys(payload.habit_ids):
            self.db.add(GoalHabitLink(goal_id=g.id, habit_id=hid))
        if payload.current_value > 0:
            self.db.add(
                GoalProgressEntry(
                    user_id=user.id,
                    goal_id=g.id,
                    delta_value=payload.current_value,
                    recorded_value=payload.current_value,
                    progress_pct=pct,
                    note="Initial progress recorded.",
                    entry_date=now.date(),
                    logged_at=now,
                )
            )
        self.eng.log_activity(
            user_id=user.id,
            action="goal.created",
            entity_type="goal",
            entity_id=g.id,
            summary=f'Created goal "{g.title}".',
        )
        self.db.commit()
        self.db.expire_all()
        return self.get_goal(user.id, g.id)

    def update_goal(self, user: User, goal_id: UUID, payload: GoalUpdateRequest) -> GoalResponse:
        g = self._get_orm(user.id, goal_id)
        if payload.title is not None:
            g.title = payload.title.strip()
        if payload.description is not None:
            g.description = payload.description.strip() or None
        if payload.clear_category:
            g.category_id = None
        elif payload.category_id is not None:
            self._validate_links(user.id, category_id=payload.category_id)
            g.category_id = payload.category_id
        if payload.priority is not None:
            g.priority = payload.priority
        if payload.unit_label is not None:
            g.unit_label = payload.unit_label.strip()
        if payload.target_value is not None:
            g.target_value = payload.target_value
            g.progress_pct = _compute_pct(g.current_value, g.target_value)
        if payload.start_date is not None:
            g.start_date = payload.start_date
        if payload.clear_due_date:
            g.due_date = None
        elif payload.due_date is not None:
            g.due_date = ensure_utc(payload.due_date)
        if payload.status is not None:
            g.status = payload.status
            if payload.status == "completed":
                g.completed_at = g.completed_at or _utcnow()
            else:
                g.completed_at = None
        if payload.task_ids is not None:
            self._validate_links(user.id, task_ids=payload.task_ids)
            g.task_links.clear()
            self.db.flush()
            for tid in dict.fromkeys(payload.task_ids):
                g.task_links.append(GoalTaskLink(goal_id=g.id, task_id=tid))
        if payload.habit_ids is not None:
            self._validate_links(user.id, habit_ids=payload.habit_ids)
            g.habit_links.clear()
            self.db.flush()
            for hid in dict.fromkeys(payload.habit_ids):
                g.habit_links.append(GoalHabitLink(goal_id=g.id, habit_id=hid))
        self.db.commit()
        self.db.expire_all()
        return self.get_goal(user.id, g.id)

    def log_progress(self, user: User, goal_id: UUID, payload: GoalProgressCreateRequest) -> GoalResponse:
        g = self._get_orm(user.id, goal_id)
        old_val = Decimal(str(g.current_value))
        new_val = payload.value if payload.mode == "set" else max(Decimal("0.00"), old_val + payload.value)
        new_val = new_val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        delta = (new_val - old_val).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        pct = _compute_pct(new_val, Decimal(str(g.target_value)))
        now = _utcnow()
        g.current_value = new_val
        g.progress_pct = pct
        if pct >= 100 and g.status != "completed":
            g.status = "completed"
            g.completed_at = now
            self.eng.create_notification(
                user=user,
                type="completion",
                title="Goal completed",
                message=f'You reached 100% on goal "{g.title}".',
            )
        elif pct < 100 and g.status in ("not_started", "completed"):
            g.status = "in_progress" if new_val > 0 else "not_started"
            g.completed_at = None
        self.db.add(
            GoalProgressEntry(
                user_id=user.id,
                goal_id=g.id,
                delta_value=delta,
                recorded_value=new_val,
                progress_pct=pct,
                note=payload.note.strip() if payload.note else None,
                entry_date=payload.entry_date or now.date(),
                logged_at=now,
            )
        )
        self.eng.log_activity(
            user_id=user.id,
            action="goal.progress_logged",
            entity_type="goal",
            entity_id=g.id,
            summary=f'Updated goal "{g.title}" ({float(pct):.0f}%).',
        )
        self.db.commit()
        self.db.expire_all()
        return self.get_goal(user.id, g.id)

    def add_milestone(self, user: User, goal_id: UUID, payload: GoalMilestoneCreateRequest) -> GoalMilestoneResponse:
        g = self._get_orm(user.id, goal_id)
        m = GoalMilestone(
            user_id=user.id,
            goal_id=g.id,
            title=payload.title.strip(),
            due_date=ensure_utc(payload.due_date),
            sort_order=payload.sort_order or len(g.milestones),
        )
        self.db.add(m)
        self.db.commit()
        self.db.refresh(m)
        return GoalMilestoneResponse(
            id=m.id,
            goal_id=m.goal_id,
            title=m.title,
            due_date=m.due_date,
            is_completed=m.is_completed,
            completed_at=m.completed_at,
            sort_order=m.sort_order,
        )

    def update_milestone(
        self, user: User, goal_id: UUID, milestone_id: UUID, payload: GoalMilestoneUpdateRequest
    ) -> GoalMilestoneResponse:
        self._get_orm(user.id, goal_id)
        m = self.db.execute(
            select(GoalMilestone).where(
                GoalMilestone.id == milestone_id,
                GoalMilestone.goal_id == goal_id,
                GoalMilestone.user_id == user.id,
            )
        ).scalar_one_or_none()
        if m is None:
            raise NotFoundError("Goal milestone not found.")
        if payload.title is not None:
            m.title = payload.title.strip()
        if payload.clear_due_date:
            m.due_date = None
        elif payload.due_date is not None:
            m.due_date = ensure_utc(payload.due_date)
        if payload.is_completed is not None:
            m.is_completed = payload.is_completed
            m.completed_at = _utcnow() if payload.is_completed else None
        self.db.commit()
        self.db.refresh(m)
        return GoalMilestoneResponse(
            id=m.id,
            goal_id=m.goal_id,
            title=m.title,
            due_date=m.due_date,
            is_completed=m.is_completed,
            completed_at=m.completed_at,
            sort_order=m.sort_order,
        )

    def delete_milestone(self, user: User, goal_id: UUID, milestone_id: UUID) -> None:
        m = self.db.execute(
            select(GoalMilestone).where(
                GoalMilestone.id == milestone_id,
                GoalMilestone.goal_id == goal_id,
                GoalMilestone.user_id == user.id,
            )
        ).scalar_one_or_none()
        if m is None:
            raise NotFoundError("Goal milestone not found.")
        self.db.delete(m)
        self.db.commit()

    def delete_goal(self, user: User, goal_id: UUID) -> None:
        g = self._get_orm(user.id, goal_id)
        g.deleted_at = _utcnow()
        self.db.commit()
