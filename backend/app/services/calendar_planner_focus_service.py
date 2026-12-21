"""Calendar feed (with DST-safe recurrence), Smart Daily Planner (My Day), and timestamp-backed Focus Timer."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BadRequestError, NotFoundError
from app.core.timezone_utils import (
    ensure_utc,
    expand_recurrence_dates,
    is_habit_scheduled_on,
    local_day_bounds_utc,
    safe_zone,
    user_today,
)
from app.models.calendar import CalendarEvent, CalendarRecurrenceRule
from app.models.goal import Goal
from app.models.habit import Habit
from app.models.planner import DailyNote, DailyPlan, DailyPriority, FocusSession
from app.models.project import Project, ProjectMilestone
from app.models.task import Task
from app.models.user import User
from app.schemas.productivity import (
    CalendarEventCreateRequest,
    CalendarEventUpdateRequest,
    CalendarItemResponse,
    DailyPlanResponse,
    DailyPlanUpdateRequest,
    FocusActionRequest,
    FocusAnalyticsResponse,
    FocusSessionResponse,
    FocusStartRequest,
)
from app.services.engagement_service import EngagementService
from app.services.habit_goal_service import GoalService, HabitService
from app.services.project_task_service import TaskService


def _utcnow() -> datetime:
    return datetime.now(UTC)


FOCUS_DEFAULTS_SECONDS = {
    "pomodoro": 25 * 60,
    "short_break": 5 * 60,
    "long_break": 15 * 60,
    "custom": 30 * 60,
}


class CalendarService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.eng = EngagementService(db)

    def _validate_links(
        self,
        user_id: UUID,
        *,
        task_id: UUID | None = None,
        project_id: UUID | None = None,
        goal_id: UUID | None = None,
    ) -> None:
        if task_id:
            if not self.db.execute(
                select(Task.id).where(Task.id == task_id, Task.user_id == user_id, Task.deleted_at.is_(None))
            ).scalar_one_or_none():
                raise BadRequestError("Linked task not found.", code="invalid_task")
        if project_id:
            if not self.db.execute(
                select(Project.id).where(Project.id == project_id, Project.user_id == user_id, Project.deleted_at.is_(None))
            ).scalar_one_or_none():
                raise BadRequestError("Linked project not found.", code="invalid_project")
        if goal_id:
            if not self.db.execute(
                select(Goal.id).where(Goal.id == goal_id, Goal.user_id == user_id, Goal.deleted_at.is_(None))
            ).scalar_one_or_none():
                raise BadRequestError("Linked goal not found.", code="invalid_goal")

    def _get_event(self, user_id: UUID, event_id: UUID) -> CalendarEvent:
        ev = (
            self.db.execute(
                select(CalendarEvent)
                .options(selectinload(CalendarEvent.recurrence_rule))
                .where(
                    CalendarEvent.id == event_id,
                    CalendarEvent.user_id == user_id,
                    CalendarEvent.deleted_at.is_(None),
                )
            )
            .unique()
            .scalar_one_or_none()
        )
        if ev is None:
            raise NotFoundError("Calendar event not found.")
        return ev

    def get_unified_feed(
        self,
        user: User,
        *,
        start_at: datetime,
        end_at: datetime,
        include_habits: bool = True,
        include_tasks: bool = True,
        include_focus: bool = True,
        include_milestones: bool = True,
    ) -> list[CalendarItemResponse]:
        tz_name = user.profile.timezone if user.profile else "UTC"
        tz = safe_zone(tz_name)
        range_start = ensure_utc(start_at) or _utcnow()
        range_end = ensure_utc(end_at) or (range_start + timedelta(days=31))
        local_start = range_start.astimezone(tz).date()
        local_end = range_end.astimezone(tz).date()

        items: list[CalendarItemResponse] = []

        # 1. Calendar Events (including DST-safe recurrence expansion)
        events = list(
            self.db.execute(
                select(CalendarEvent)
                .options(selectinload(CalendarEvent.recurrence_rule))
                .where(
                    CalendarEvent.user_id == user.id,
                    CalendarEvent.deleted_at.is_(None),
                    CalendarEvent.start_at <= range_end,
                )
            )
            .unique()
            .scalars()
            .all()
        )
        for ev in events:
            ev_tz = safe_zone(ev.timezone or tz_name)
            ev_start_utc = ensure_utc(ev.start_at)
            ev_end_utc = ensure_utc(ev.end_at)
            assert ev_start_utc and ev_end_utc
            duration = max(timedelta(minutes=15), ev_end_utc - ev_start_utc)

            if ev.recurrence_rule is None:
                if ev_end_utc >= range_start and ev_start_utc <= range_end:
                    items.append(
                        CalendarItemResponse(
                            uid=f"event:{ev.id}",
                            source_type="event",
                            source_id=ev.id,
                            title=ev.title,
                            description=ev.description,
                            event_type=ev.event_type,
                            color=ev.color,  # type: ignore[arg-type]
                            start_at=ev_start_utc,
                            end_at=ev_end_utc,
                            all_day=ev.all_day,
                            is_recurring=False,
                            draggable=True,
                            task_id=ev.task_id,
                            project_id=ev.project_id,
                            goal_id=ev.goal_id,
                        )
                    )
            else:
                rule = ev.recurrence_rule
                ev_local = ev_start_utc.astimezone(ev_tz)
                dates = expand_recurrence_dates(
                    start_date=ev_local.date(),
                    range_start=local_start,
                    range_end=local_end,
                    frequency=rule.frequency,
                    interval=rule.interval,
                    by_weekdays=list(rule.by_weekdays_json or []),
                    until_date=rule.until_date,
                    count_limit=rule.count_limit,
                    exception_dates=set(rule.exception_dates_json or []),
                )
                r_meta = {
                    "frequency": rule.frequency,
                    "interval": rule.interval,
                    "by_weekdays": list(rule.by_weekdays_json or []),
                    "until_date": rule.until_date.isoformat() if rule.until_date else None,
                    "count_limit": rule.count_limit,
                }
                for d in dates:
                    occ_start = datetime.combine(d, ev_local.time(), tzinfo=ev_tz).astimezone(UTC)
                    occ_end = occ_start + duration
                    items.append(
                        CalendarItemResponse(
                            uid=f"event:{ev.id}:{d.isoformat()}",
                            source_type="event",
                            source_id=ev.id,
                            title=ev.title,
                            description=ev.description,
                            event_type=ev.event_type,
                            color=ev.color,  # type: ignore[arg-type]
                            start_at=occ_start,
                            end_at=occ_end,
                            all_day=ev.all_day,
                            is_recurring=True,
                            draggable=True,
                            task_id=ev.task_id,
                            project_id=ev.project_id,
                            goal_id=ev.goal_id,
                            recurrence=r_meta,
                        )
                    )

        # 2. Scheduled tasks & task deadlines
        if include_tasks:
            tasks = list(
                self.db.execute(
                    select(Task).where(
                        Task.user_id == user.id,
                        Task.deleted_at.is_(None),
                    )
                )
                .scalars()
                .all()
            )
            for t in tasks:
                if t.scheduled_start:
                    ts = ensure_utc(t.scheduled_start)
                    te = ensure_utc(t.scheduled_end) or (ts + timedelta(minutes=t.estimated_minutes or 30))  # type: ignore[operator]
                    if te >= range_start and ts <= range_end:  # type: ignore[operator]
                        items.append(
                            CalendarItemResponse(
                                uid=f"task_sched:{t.id}",
                                source_type="task_scheduled",
                                source_id=t.id,
                                title=t.title,
                                description=t.description,
                                event_type="task",
                                color="blue" if t.priority in ("low", "medium") else "amber" if t.priority == "high" else "rose",
                                start_at=ts,  # type: ignore[arg-type]
                                end_at=te,
                                all_day=False,
                                is_completed=(t.status == "done"),
                                draggable=True,
                                task_id=t.id,
                                project_id=t.project_id,
                            )
                        )
                if t.due_at and (not t.scheduled_start or t.due_at.date() != t.scheduled_start.date()):
                    td = ensure_utc(t.due_at)
                    assert td
                    if range_start <= td <= range_end:
                        items.append(
                            CalendarItemResponse(
                                uid=f"task_due:{t.id}",
                                source_type="task_deadline",
                                source_id=t.id,
                                title=f"Due: {t.title}",
                                description=t.description,
                                event_type="deadline",
                                color="rose" if t.status != "done" else "emerald",
                                start_at=td,
                                end_at=td + timedelta(minutes=30),
                                all_day=True,
                                is_completed=(t.status == "done"),
                                draggable=True,
                                task_id=t.id,
                                project_id=t.project_id,
                            )
                        )

        # 3. Focus sessions
        if include_focus:
            sessions = list(
                self.db.execute(
                    select(FocusSession).where(
                        FocusSession.user_id == user.id,
                        FocusSession.started_at >= range_start,
                        FocusSession.started_at <= range_end,
                    )
                )
                .scalars()
                .all()
            )
            for s in sessions:
                ss = ensure_utc(s.started_at)
                assert ss
                se = ensure_utc(s.ended_at) or (ss + timedelta(seconds=max(60, s.actual_seconds or s.planned_seconds)))
                items.append(
                    CalendarItemResponse(
                        uid=f"focus:{s.id}",
                        source_type="focus_session",
                        source_id=s.id,
                        title=s.label or f"Focus ({s.mode.replace('_', ' ')})",
                        description=s.notes,
                        event_type="focus",
                        color="violet",
                        start_at=ss,
                        end_at=se,
                        all_day=False,
                        is_completed=(s.status == "completed"),
                        draggable=False,
                        task_id=s.task_id,
                        project_id=s.project_id,
                    )
                )

        # 4. Project milestones & Goal deadlines
        if include_milestones:
            milestones = list(
                self.db.execute(
                    select(ProjectMilestone).where(
                        ProjectMilestone.user_id == user.id,
                        ProjectMilestone.due_date.is_not(None),
                        ProjectMilestone.due_date >= range_start,
                        ProjectMilestone.due_date <= range_end,
                    )
                )
                .scalars()
                .all()
            )
            for m in milestones:
                md = ensure_utc(m.due_date)
                assert md
                items.append(
                    CalendarItemResponse(
                        uid=f"milestone:{m.id}",
                        source_type="milestone",
                        source_id=m.id,
                        title=f"Milestone: {m.title}",
                        description=m.description,
                        event_type="milestone",
                        color="emerald" if m.is_completed else "cyan",
                        start_at=md,
                        end_at=md + timedelta(minutes=30),
                        all_day=True,
                        is_completed=m.is_completed,
                        draggable=False,
                        project_id=m.project_id,
                    )
                )

            goals = list(
                self.db.execute(
                    select(Goal).where(
                        Goal.user_id == user.id,
                        Goal.deleted_at.is_(None),
                        Goal.due_date.is_not(None),
                        Goal.due_date >= range_start,
                        Goal.due_date <= range_end,
                    )
                )
                .scalars()
                .all()
            )
            for g in goals:
                gd = ensure_utc(g.due_date)
                assert gd
                items.append(
                    CalendarItemResponse(
                        uid=f"goal:{g.id}",
                        source_type="goal_deadline",
                        source_id=g.id,
                        title=f"Goal: {g.title}",
                        description=g.description,
                        event_type="deadline",
                        color="amber" if g.status != "completed" else "emerald",
                        start_at=gd,
                        end_at=gd + timedelta(minutes=30),
                        all_day=True,
                        is_completed=(g.status == "completed"),
                        draggable=False,
                        goal_id=g.id,
                    )
                )

        # 5. Scheduled habits (within capped range <= 62 days for crisp month/week calendars)
        if include_habits and (local_end - local_start).days <= 62:
            habits = list(
                self.db.execute(
                    select(Habit)
                    .options(selectinload(Habit.logs))
                    .where(Habit.user_id == user.id, Habit.deleted_at.is_(None), Habit.is_paused.is_(False))
                )
                .unique()
                .scalars()
                .all()
            )
            for h in habits:
                done_dates = {lg.log_date for lg in h.logs if lg.completed}
                rem_h, rem_m = (9, 0)
                if h.reminder_time:
                    parts = h.reminder_time.split(":")
                    rem_h, rem_m = int(parts[0]), int(parts[1])
                cur = max(local_start, h.start_date)
                while cur <= local_end:
                    if is_habit_scheduled_on(
                        check_date=cur,
                        habit_start=h.start_date,
                        frequency_type=h.frequency_type,
                        interval_days=h.interval_days,
                        target_weekdays=list(h.target_weekdays_json or []),
                        rest_weekdays=list(h.rest_weekdays_json or []),
                    ):
                        hs = datetime.combine(cur, time(rem_h, rem_m), tzinfo=tz).astimezone(UTC)
                        items.append(
                            CalendarItemResponse(
                                uid=f"habit:{h.id}:{cur.isoformat()}",
                                source_type="habit",
                                source_id=h.id,
                                title=h.name,
                                event_type="habit",
                                color=h.color,  # type: ignore[arg-type]
                                start_at=hs,
                                end_at=hs + timedelta(minutes=30),
                                all_day=True,
                                is_recurring=True,
                                is_completed=(cur in done_dates),
                                draggable=False,
                            )
                        )
                    cur += timedelta(days=1)

        items.sort(key=lambda x: x.start_at)
        return items

    def create_event(self, user: User, payload: CalendarEventCreateRequest) -> CalendarItemResponse:
        s = ensure_utc(payload.start_at)
        e = ensure_utc(payload.end_at)
        assert s and e
        if e <= s:
            raise BadRequestError("Event end time must be after start time.", code="invalid_time_range")
        self._validate_links(user.id, task_id=payload.task_id, project_id=payload.project_id, goal_id=payload.goal_id)

        rule_id = None
        if payload.recurrence is not None:
            rule = CalendarRecurrenceRule(
                user_id=user.id,
                frequency=payload.recurrence.frequency,
                interval=payload.recurrence.interval,
                by_weekdays_json=payload.recurrence.by_weekdays,
                until_date=payload.recurrence.until_date,
                count_limit=payload.recurrence.count_limit,
            )
            self.db.add(rule)
            self.db.flush()
            rule_id = rule.id

        tz_name = user.profile.timezone if user.profile else "UTC"
        ev = CalendarEvent(
            user_id=user.id,
            recurrence_rule_id=rule_id,
            task_id=payload.task_id,
            project_id=payload.project_id,
            goal_id=payload.goal_id,
            title=payload.title.strip(),
            description=payload.description.strip() if payload.description else None,
            event_type=payload.event_type,
            color=payload.color,
            timezone=tz_name,
            start_at=s,
            end_at=e,
            all_day=payload.all_day,
            reminder_minutes_before=payload.reminder_minutes_before,
        )
        self.db.add(ev)
        self.db.flush()
        self.eng.log_activity(
            user_id=user.id,
            action="calendar.event_created",
            entity_type="calendar_event",
            entity_id=ev.id,
            summary=f'Scheduled event "{ev.title}".',
        )
        self.db.commit()
        return CalendarItemResponse(
            uid=f"event:{ev.id}",
            source_type="event",
            source_id=ev.id,
            title=ev.title,
            description=ev.description,
            event_type=ev.event_type,
            color=ev.color,  # type: ignore[arg-type]
            start_at=ev.start_at,
            end_at=ev.end_at,
            all_day=ev.all_day,
            is_recurring=bool(ev.recurrence_rule_id),
            draggable=True,
            task_id=ev.task_id,
            project_id=ev.project_id,
            goal_id=ev.goal_id,
        )

    def update_event(self, user: User, event_id: UUID, payload: CalendarEventUpdateRequest) -> CalendarItemResponse:
        ev = self._get_event(user.id, event_id)
        if payload.title is not None:
            ev.title = payload.title.strip()
        if payload.description is not None:
            ev.description = payload.description.strip() or None
        if payload.event_type is not None:
            ev.event_type = payload.event_type
        if payload.color is not None:
            ev.color = payload.color
        if payload.start_at is not None:
            ev.start_at = ensure_utc(payload.start_at)  # type: ignore[assignment]
        if payload.end_at is not None:
            ev.end_at = ensure_utc(payload.end_at)  # type: ignore[assignment]
        if ev.end_at <= ev.start_at:
            raise BadRequestError("Event end time must be after start time.", code="invalid_time_range")
        if payload.all_day is not None:
            ev.all_day = payload.all_day
        if payload.reminder_minutes_before is not None:
            ev.reminder_minutes_before = payload.reminder_minutes_before
        if payload.clear_task:
            ev.task_id = None
        elif payload.task_id is not None:
            self._validate_links(user.id, task_id=payload.task_id)
            ev.task_id = payload.task_id
        if payload.clear_project:
            ev.project_id = None
        elif payload.project_id is not None:
            self._validate_links(user.id, project_id=payload.project_id)
            ev.project_id = payload.project_id
        if payload.clear_goal:
            ev.goal_id = None
        elif payload.goal_id is not None:
            self._validate_links(user.id, goal_id=payload.goal_id)
            ev.goal_id = payload.goal_id
        if payload.clear_recurrence:
            ev.recurrence_rule_id = None
        elif payload.recurrence is not None:
            rule = CalendarRecurrenceRule(
                user_id=user.id,
                frequency=payload.recurrence.frequency,
                interval=payload.recurrence.interval,
                by_weekdays_json=payload.recurrence.by_weekdays,
                until_date=payload.recurrence.until_date,
                count_limit=payload.recurrence.count_limit,
            )
            self.db.add(rule)
            self.db.flush()
            ev.recurrence_rule_id = rule.id

        self.db.commit()
        return CalendarItemResponse(
            uid=f"event:{ev.id}",
            source_type="event",
            source_id=ev.id,
            title=ev.title,
            description=ev.description,
            event_type=ev.event_type,
            color=ev.color,  # type: ignore[arg-type]
            start_at=ev.start_at,
            end_at=ev.end_at,
            all_day=ev.all_day,
            is_recurring=bool(ev.recurrence_rule_id),
            draggable=True,
            task_id=ev.task_id,
            project_id=ev.project_id,
            goal_id=ev.goal_id,
        )

    def delete_event(self, user: User, event_id: UUID) -> None:
        ev = self._get_event(user.id, event_id)
        ev.deleted_at = _utcnow()
        self.db.commit()


class FocusService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.eng = EngagementService(db)

    def _compute_elapsed(self, s: FocusSession, now: datetime) -> int:
        if s.status == "running" and s.last_resumed_at:
            return s.elapsed_seconds + max(0, int((now - ensure_utc(s.last_resumed_at)).total_seconds()))  # type: ignore[operator]
        if s.status in ("completed", "stopped"):
            return s.actual_seconds
        return s.elapsed_seconds

    def _serialize(self, s: FocusSession, titles: dict[UUID, str], projects: dict[UUID, str]) -> FocusSessionResponse:
        now = _utcnow()
        elapsed = self._compute_elapsed(s, now)
        remaining = max(0, s.planned_seconds - elapsed) if s.status in ("running", "paused") else 0
        return FocusSessionResponse(
            id=s.id,
            task_id=s.task_id,
            task_title=titles.get(s.task_id) if s.task_id else None,
            project_id=s.project_id,
            project_name=projects.get(s.project_id) if s.project_id else None,
            label=s.label,
            mode=s.mode,  # type: ignore[arg-type]
            status=s.status,  # type: ignore[arg-type]
            planned_seconds=s.planned_seconds,
            elapsed_seconds=elapsed,
            remaining_seconds=remaining,
            actual_seconds=s.actual_seconds if s.status in ("completed", "stopped") else elapsed,
            interruptions=s.interruptions,
            notes=s.notes,
            started_at=s.started_at,
            last_resumed_at=s.last_resumed_at,
            ended_at=s.ended_at,
        )

    def _lookup_maps(self, user_id: UUID, sessions: list[FocusSession]) -> tuple[dict[UUID, str], dict[UUID, str]]:
        tids = {s.task_id for s in sessions if s.task_id}
        pids = {s.project_id for s in sessions if s.project_id}
        t_map = dict(
            self.db.execute(select(Task.id, Task.title).where(Task.user_id == user_id, Task.id.in_(tids))).all()
        ) if tids else {}
        p_map = dict(
            self.db.execute(select(Project.id, Project.name).where(Project.user_id == user_id, Project.id.in_(pids))).all()
        ) if pids else {}
        return t_map, p_map

    def _get_orm(self, user_id: UUID, session_id: UUID) -> FocusSession:
        s = self.db.execute(
            select(FocusSession).where(FocusSession.id == session_id, FocusSession.user_id == user_id)
        ).scalar_one_or_none()
        if s is None:
            raise NotFoundError("Focus session not found.")
        return s

    def get_active(self, user_id: UUID) -> FocusSessionResponse | None:
        s = self.db.execute(
            select(FocusSession)
            .where(FocusSession.user_id == user_id, FocusSession.status.in_(("running", "paused")))
            .order_by(FocusSession.started_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if s is None:
            return None
        tm, pm = self._lookup_maps(user_id, [s])
        return self._serialize(s, tm, pm)

    def start(self, user: User, payload: FocusStartRequest) -> FocusSessionResponse:
        # Stop any currently running/paused timer cleanly to enforce one active focus session per user
        active = self.db.execute(
            select(FocusSession).where(FocusSession.user_id == user.id, FocusSession.status.in_(("running", "paused")))
        ).scalars().all()
        now = _utcnow()
        for prev in active:
            elapsed = self._compute_elapsed(prev, now)
            prev.elapsed_seconds = elapsed
            prev.actual_seconds = elapsed
            prev.status = "stopped"
            prev.ended_at = now
            prev.last_resumed_at = None

        project_id = payload.project_id
        if payload.task_id:
            task = self.db.execute(
                select(Task).where(Task.id == payload.task_id, Task.user_id == user.id, Task.deleted_at.is_(None))
            ).scalar_one_or_none()
            if task is None:
                raise BadRequestError("Linked task not found.", code="invalid_task")
            if project_id is None and task.project_id is not None:
                project_id = task.project_id
        if project_id:
            if not self.db.execute(
                select(Project.id).where(Project.id == project_id, Project.user_id == user.id, Project.deleted_at.is_(None))
            ).scalar_one_or_none():
                raise BadRequestError("Linked project not found.", code="invalid_project")

        planned_sec = (
            payload.planned_minutes * 60
            if payload.planned_minutes
            else FOCUS_DEFAULTS_SECONDS.get(payload.mode, 1500)
        )
        s = FocusSession(
            user_id=user.id,
            task_id=payload.task_id,
            project_id=project_id,
            label=payload.label.strip() if payload.label else None,
            mode=payload.mode,
            status="running",
            planned_seconds=planned_sec,
            elapsed_seconds=0,
            actual_seconds=0,
            started_at=now,
            last_resumed_at=now,
        )
        self.db.add(s)
        self.db.commit()
        tm, pm = self._lookup_maps(user.id, [s])
        return self._serialize(s, tm, pm)

    def pause(self, user: User, session_id: UUID) -> FocusSessionResponse:
        s = self._get_orm(user.id, session_id)
        if s.status != "running":
            raise BadRequestError("Session is not currently running.")
        now = _utcnow()
        s.elapsed_seconds = self._compute_elapsed(s, now)
        s.status = "paused"
        s.last_resumed_at = None
        self.db.commit()
        tm, pm = self._lookup_maps(user.id, [s])
        return self._serialize(s, tm, pm)

    def resume(self, user: User, session_id: UUID) -> FocusSessionResponse:
        s = self._get_orm(user.id, session_id)
        if s.status != "paused":
            raise BadRequestError("Session is not paused.")
        s.status = "running"
        s.last_resumed_at = _utcnow()
        self.db.commit()
        tm, pm = self._lookup_maps(user.id, [s])
        return self._serialize(s, tm, pm)

    def interrupt(self, user: User, session_id: UUID) -> FocusSessionResponse:
        s = self._get_orm(user.id, session_id)
        s.interruptions += 1
        self.db.commit()
        tm, pm = self._lookup_maps(user.id, [s])
        return self._serialize(s, tm, pm)

    def finish(
        self, user: User, session_id: UUID, payload: FocusActionRequest, *, completed: bool
    ) -> FocusSessionResponse:
        s = self._get_orm(user.id, session_id)
        if s.status in ("completed", "stopped"):
            tm, pm = self._lookup_maps(user.id, [s])
            return self._serialize(s, tm, pm)
        now = _utcnow()
        elapsed = self._compute_elapsed(s, now)
        s.elapsed_seconds = elapsed
        s.actual_seconds = min(elapsed, s.planned_seconds) if completed and elapsed > s.planned_seconds else elapsed
        s.status = "completed" if completed else "stopped"
        s.ended_at = now
        s.last_resumed_at = None
        if payload.notes is not None:
            s.notes = payload.notes.strip() or None
        if payload.interruptions is not None:
            s.interruptions = payload.interruptions

        # Sync actual duration to linked task for focus work modes
        if payload.sync_task_duration and s.task_id and s.mode in ("pomodoro", "custom"):
            add_mins = max(0, round(s.actual_seconds / 60))
            if add_mins > 0:
                task = self.db.execute(
                    select(Task).where(Task.id == s.task_id, Task.user_id == user.id)
                ).scalar_one_or_none()
                if task:
                    task.actual_minutes += add_mins

        if completed:
            mins = max(1, round(s.actual_seconds / 60))
            self.eng.create_notification(
                user=user,
                type="focus_complete",
                title="Focus session completed",
                message=f'Completed {mins} min ({s.mode.replace("_", " ")}){f": {s.label}" if s.label else ""}.',
            )
            self.eng.log_activity(
                user_id=user.id,
                action="focus.completed",
                entity_type="focus_session",
                entity_id=s.id,
                summary=f"Completed {mins}-minute focus session.",
            )
        self.db.commit()
        tm, pm = self._lookup_maps(user.id, [s])
        return self._serialize(s, tm, pm)

    def history(self, user_id: UUID, *, limit: int = 40) -> list[FocusSessionResponse]:
        rows = list(
            self.db.execute(
                select(FocusSession)
                .where(FocusSession.user_id == user_id)
                .order_by(FocusSession.started_at.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )
        tm, pm = self._lookup_maps(user_id, rows)
        return [self._serialize(s, tm, pm) for s in rows]

    def analytics(self, user: User, *, days: int = 30) -> FocusAnalyticsResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        today = user_today(tz_name)
        tz = safe_zone(tz_name)
        since_date = today - timedelta(days=days - 1)
        since_utc, _ = local_day_bounds_utc(since_date, tz_name)

        rows = list(
            self.db.execute(
                select(FocusSession)
                .where(
                    FocusSession.user_id == user.id,
                    FocusSession.started_at >= since_utc,
                    FocusSession.mode.in_(("pomodoro", "custom")),
                )
                .order_by(FocusSession.started_at.asc())
            )
            .scalars()
            .all()
        )
        tm, pm = self._lookup_maps(user.id, rows)
        day_secs: dict[date, int] = defaultdict(int)
        proj_secs: dict[str, int] = defaultdict(int)
        task_secs: dict[str, int] = defaultdict(int)
        total_secs = 0
        completed_count = 0

        for s in rows:
            secs = s.actual_seconds if s.status in ("completed", "stopped") else self._compute_elapsed(s, _utcnow())
            total_secs += secs
            if s.status == "completed":
                completed_count += 1
            ld = ensure_utc(s.started_at).astimezone(tz).date()  # type: ignore[union-attr]
            day_secs[ld] += secs
            proj_secs[pm.get(s.project_id, "No project") if s.project_id else "No project"] += secs
            if s.task_id:
                task_secs[tm.get(s.task_id, "Task")] += secs

        daily_mins = round(day_secs.get(today, 0) / 60)
        weekly_mins = round(sum(day_secs.get(today - timedelta(days=i), 0) for i in range(7)) / 60)
        monthly_mins = round(sum(day_secs.get(today - timedelta(days=i), 0) for i in range(30)) / 60)
        avg_mins = round((total_secs / len(rows)) / 60, 1) if rows else 0.0

        daily_series = [
            {
                "date": (today - timedelta(days=i)).isoformat(),
                "label": (today - timedelta(days=i)).strftime("%b %d"),
                "minutes": round(day_secs.get(today - timedelta(days=i), 0) / 60),
            }
            for i in range(min(days, 30) - 1, -1, -1)
        ]

        return FocusAnalyticsResponse(
            daily_minutes=daily_mins,
            weekly_minutes=weekly_mins,
            monthly_minutes=monthly_mins,
            average_session_minutes=avg_mins,
            total_sessions=len(rows),
            completed_sessions=completed_count,
            daily_series=daily_series,
            by_project=[{"name": k, "minutes": round(v / 60)} for k, v in sorted(proj_secs.items(), key=lambda x: -x[1])[:8]],
            by_task=[{"name": k, "minutes": round(v / 60)} for k, v in sorted(task_secs.items(), key=lambda x: -x[1])[:8]],
        )


class DailyPlannerService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get_or_create_plan(self, user_id: UUID, plan_date: date) -> DailyPlan:
        plan = (
            self.db.execute(
                select(DailyPlan)
                .options(selectinload(DailyPlan.priorities), selectinload(DailyPlan.note))
                .where(DailyPlan.user_id == user_id, DailyPlan.plan_date == plan_date)
            )
            .unique()
            .scalar_one_or_none()
        )
        if plan is None:
            plan = DailyPlan(user_id=user_id, plan_date=plan_date)
            self.db.add(plan)
            self.db.flush()
            self.db.refresh(plan, attribute_names=["priorities", "note"])
        return plan

    def get_my_day(self, user: User, target_date: date | None = None) -> DailyPlanResponse:
        tz_name = user.profile.timezone if user.profile else "UTC"
        plan_date = target_date or user_today(tz_name)
        day_start, day_end = local_day_bounds_utc(plan_date, tz_name)
        plan = self._get_or_create_plan(user.id, plan_date)
        self.db.commit()

        task_svc = TaskService(self.db)
        all_tasks = list(
            self.db.execute(
                select(Task)
                .options(selectinload(Task.subtasks), selectinload(Task.comments), selectinload(Task.occurrences))
                .where(Task.user_id == user.id, Task.deleted_at.is_(None))
                .order_by(Task.sort_order.asc(), Task.created_at.desc())
            )
            .unique()
            .scalars()
            .all()
        )
        serialized = task_svc._serialize_batch(user.id, all_tasks)
        scheduled = [t for t in serialized if t.scheduled_start and day_start <= t.scheduled_start < day_end]
        due_today = [
            t
            for t in serialized
            if t.status != "done" and t.due_at and day_start <= t.due_at < day_end
            and t.id not in {x.id for x in scheduled}
        ]
        overdue = [t for t in serialized if t.is_overdue and t.status != "done"]
        completed_today = [
            t for t in serialized if t.status == "done" and t.completed_at and day_start <= t.completed_at < day_end
        ]

        cal_items = CalendarService(self.db).get_unified_feed(
            user,
            start_at=day_start,
            end_at=day_end,
            include_habits=False,
            include_tasks=False,
            include_focus=False,
        )
        habits = HabitService(self.db).list_habits(user, include_paused=False)
        goals = [g for g in GoalService(self.db).list_goals(user.id) if g.status in ("in_progress", "not_started")][:6]
        focus_svc = FocusService(self.db)
        today_focus_orms = list(
            self.db.execute(
                select(FocusSession)
                .where(
                    FocusSession.user_id == user.id,
                    FocusSession.started_at >= day_start,
                    FocusSession.started_at < day_end,
                )
                .order_by(FocusSession.started_at.desc())
            )
            .scalars()
            .all()
        )
        tm, pm = focus_svc._lookup_maps(user.id, today_focus_orms)
        focus_today = [focus_svc._serialize(s, tm, pm) for s in today_focus_orms]
        focus_mins = round(
            sum(s.actual_seconds for s in focus_today if s.mode in ("pomodoro", "custom")) / 60
        )

        # Daily completion % across planned tasks + scheduled habits + priorities
        planned_ids = {t.id for t in scheduled} | {t.id for t in due_today} | {t.id for t in completed_today}
        done_tasks = sum(1 for t in serialized if t.id in planned_ids and t.status == "done")
        sched_habits = [h for h in habits if h.scheduled_today]
        done_habits = sum(1 for h in sched_habits if h.completed_today)
        done_prio = sum(1 for p in plan.priorities if p.is_completed)
        total_units = len(planned_ids) + len(sched_habits) + len(plan.priorities)
        done_units = done_tasks + done_habits + done_prio
        pct = round((done_units / total_units) * 100.0, 1) if total_units else 0.0

        return DailyPlanResponse(
            plan_date=plan_date,
            timezone=tz_name,
            daily_goals_text=plan.daily_goals_text,
            note_content=plan.note.content if plan.note else "",
            priorities=[
                {
                    "id": str(p.id),
                    "rank": p.rank,
                    "title": p.title,
                    "task_id": str(p.task_id) if p.task_id else None,
                    "is_completed": p.is_completed,
                }
                for p in plan.priorities
            ],
            scheduled_tasks=scheduled,
            due_today_tasks=due_today,
            overdue_tasks=overdue,
            completed_today_tasks=completed_today,
            upcoming_events=cal_items,
            habits_today=habits,
            focus_sessions_today=focus_today,
            active_goals=goals,
            completion_pct=pct,
            focus_minutes_today=focus_mins,
            focus_target_minutes=user.preferences.daily_focus_target_minutes if user.preferences else 120,
        )

    def update_my_day(self, user: User, target_date: date, payload: DailyPlanUpdateRequest) -> DailyPlanResponse:
        plan = self._get_or_create_plan(user.id, target_date)
        if payload.daily_goals_text is not None:
            plan.daily_goals_text = payload.daily_goals_text
        if payload.note_content is not None:
            if plan.note is None:
                plan.note = DailyNote(user_id=user.id, daily_plan_id=plan.id, content=payload.note_content)
            else:
                plan.note.content = payload.note_content
        if payload.priorities is not None:
            plan.priorities.clear()
            self.db.flush()
            seen_ranks: set[int] = set()
            for item in payload.priorities[:3]:
                if item.rank in seen_ranks:
                    continue
                seen_ranks.add(item.rank)
                self.db.add(
                    DailyPriority(
                        user_id=user.id,
                        daily_plan_id=plan.id,
                        rank=item.rank,
                        title=item.title.strip(),
                        task_id=item.task_id,
                        is_completed=item.is_completed,
                        completed_at=_utcnow() if item.is_completed else None,
                    )
                )
        self.db.commit()
        self.db.expire_all()
        return self.get_my_day(user, target_date)
