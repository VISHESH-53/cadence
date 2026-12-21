"""Background tasks: deadline reminders, overdue alerts, and expired token cleanup."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import joinedload

from app.core.config import Settings, get_settings
from app.core.database import get_session_factory
from app.core.email import EmailService
from app.core.timezone_utils import is_habit_scheduled_on, safe_zone, user_today
from app.models.goal import Goal
from app.models.habit import Habit
from app.models.project import ProjectMilestone
from app.models.task import Task
from app.models.tracker import Tracker
from app.models.user import EmailVerificationToken, PasswordResetToken, User, UserSession
from app.services.engagement_service import EngagementService
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def run_deadline_reminder_scan(settings_override: Settings | None = None) -> dict[str, int]:
    """Scan active trackers and create deduped upcoming/overdue notifications."""
    settings = settings_override or get_settings()
    email_svc = EmailService(settings)
    factory = get_session_factory()
    now = _utcnow()
    max_window = now + timedelta(hours=168)
    created_reminders = 0
    created_overdue = 0

    with factory() as db:
        stmt = (
            select(Tracker)
            .where(
                Tracker.deleted_at.is_(None),
                Tracker.is_archived.is_(False),
                Tracker.status != "completed",
                Tracker.due_date.is_not(None),
                Tracker.due_date <= max_window,
            )
        )
        trackers = list(db.execute(stmt).scalars().all())
        if trackers:
            user_ids = {t.user_id for t in trackers}
            users = {
                u.id: u
                for u in db.execute(
                    select(User)
                    .options(joinedload(User.profile), joinedload(User.preferences))
                    .where(User.id.in_(user_ids), User.deleted_at.is_(None), User.is_active.is_(True))
                )
                .unique()
                .scalars()
                .all()
            }
            eng = EngagementService(db)

            for t in trackers:
                user = users.get(t.user_id)
                if user is None or t.due_date is None:
                    continue
                prefs = user.preferences
                hours_before = prefs.reminder_hours_before if prefs else 24

                if t.due_date < now:
                    dedupe = f"overdue:{t.id}:{t.due_date.date().isoformat()}"
                    note = eng.create_notification(
                        user=user,
                        tracker_id=t.id,
                        type="overdue",
                        title="Tracker overdue",
                        message=f'"{t.title}" passed its deadline on {t.due_date.strftime("%b %d, %Y")}.',
                        dedupe_key=dedupe,
                    )
                    if note:
                        created_overdue += 1
                        if prefs and prefs.email_notifications and prefs.deadline_reminders and user.email_verified_at:
                            email_svc.send_deadline_reminder(
                                to=user.email,
                                full_name=user.profile.full_name if user.profile else user.email,
                                tracker_title=t.title,
                                tracker_id=str(t.id),
                                due_label=f"overdue since {t.due_date.strftime('%b %d, %Y')}",
                            )
                elif t.due_date <= now + timedelta(hours=hours_before):
                    dedupe = f"reminder:{t.id}:{t.due_date.date().isoformat()}"
                    hours_left = max(1, int((t.due_date - now).total_seconds() // 3600))
                    note = eng.create_notification(
                        user=user,
                        tracker_id=t.id,
                        type="deadline_reminder",
                        title="Upcoming deadline",
                        message=f'"{t.title}" is due in approximately {hours_left} hour(s).',
                        dedupe_key=dedupe,
                    )
                    if note:
                        created_reminders += 1
                        if prefs and prefs.email_notifications and prefs.deadline_reminders and user.email_verified_at:
                            email_svc.send_deadline_reminder(
                                to=user.email,
                                full_name=user.profile.full_name if user.profile else user.email,
                                tracker_title=t.title,
                                tracker_id=str(t.id),
                                due_label=f"due in about {hours_left} hour(s)",
                            )
            db.commit()

    # Scan task reminders, habit reminders, goal deadlines, and project milestones
    extra_counts = _scan_productivity_reminders(now, max_window)
    logger.info(
        "Deadline reminder scan completed",
        extra={"extra_data": {"reminders": created_reminders, "overdue": created_overdue, **extra_counts}},
    )
    return {"reminders": created_reminders, "overdue": created_overdue, **extra_counts}


def _scan_productivity_reminders(now: datetime, max_window: datetime) -> dict[str, int]:
    factory = get_session_factory()
    counts = {"task_reminders": 0, "habit_reminders": 0, "goal_alerts": 0, "milestone_alerts": 0}
    with factory() as db:
        eng = EngagementService(db)

        def _load_users(uids: set) -> dict:
            if not uids:
                return {}
            return {
                u.id: u
                for u in db.execute(
                    select(User)
                    .options(joinedload(User.profile), joinedload(User.preferences))
                    .where(User.id.in_(uids), User.deleted_at.is_(None), User.is_active.is_(True))
                )
                .unique()
                .scalars()
                .all()
            }

        # 1. Task reminders due now or within past 24h
        tasks = list(
            db.execute(
                select(Task).where(
                    Task.deleted_at.is_(None),
                    Task.status != "done",
                    Task.reminder_at.is_not(None),
                    Task.reminder_at <= now,
                    Task.reminder_at >= now - timedelta(hours=24),
                )
            )
            .scalars()
            .all()
        )
        t_users = _load_users({t.user_id for t in tasks})
        for t in tasks:
            u = t_users.get(t.user_id)
            if not u or not t.reminder_at:
                continue
            note = eng.create_notification(
                user=u,
                type="task_reminder",
                title="Task reminder",
                message=f'Reminder for task "{t.title}".',
                dedupe_key=f"task_rem:{t.id}:{t.reminder_at.date().isoformat()}",
            )
            if note:
                counts["task_reminders"] += 1

        # 2. Habit reminders matching current user local hour
        habits = list(
            db.execute(
                select(Habit).where(
                    Habit.deleted_at.is_(None),
                    Habit.is_paused.is_(False),
                    Habit.reminder_time.is_not(None),
                )
            )
            .scalars()
            .all()
        )
        h_users = _load_users({h.user_id for h in habits})
        for h in habits:
            u = h_users.get(h.user_id)
            if not u or not h.reminder_time:
                continue
            tz_name = u.profile.timezone if u.profile else "UTC"
            today_local = user_today(tz_name, now)
            now_local = now.astimezone(safe_zone(tz_name))
            rem_h = int(h.reminder_time.split(":")[0])
            if now_local.hour != rem_h:
                continue
            if not is_habit_scheduled_on(
                check_date=today_local,
                habit_start=h.start_date,
                frequency_type=h.frequency_type,
                interval_days=h.interval_days,
                target_weekdays=list(h.target_weekdays_json or []),
                rest_weekdays=list(h.rest_weekdays_json or []),
            ):
                continue
            note = eng.create_notification(
                user=u,
                type="habit_reminder",
                title="Habit reminder",
                message=f'Time to check in on "{h.name}".',
                dedupe_key=f"habit_rem:{h.id}:{today_local.isoformat()}",
            )
            if note:
                counts["habit_reminders"] += 1

        # 3. Goal deadlines within next 24h
        goals = list(
            db.execute(
                select(Goal).where(
                    Goal.deleted_at.is_(None),
                    Goal.status != "completed",
                    Goal.due_date.is_not(None),
                    Goal.due_date <= now + timedelta(hours=24),
                    Goal.due_date >= now - timedelta(days=2),
                )
            )
            .scalars()
            .all()
        )
        g_users = _load_users({g.user_id for g in goals})
        for g in goals:
            u = g_users.get(g.user_id)
            if not u or not g.due_date:
                continue
            note = eng.create_notification(
                user=u,
                type="goal_deadline",
                title="Goal deadline approaching",
                message=f'Goal "{g.title}" deadline is {g.due_date.strftime("%b %d, %Y")}.',
                dedupe_key=f"goal_due:{g.id}:{g.due_date.date().isoformat()}",
            )
            if note:
                counts["goal_alerts"] += 1

        # 4. Project milestones within next 24h
        milestones = list(
            db.execute(
                select(ProjectMilestone).where(
                    ProjectMilestone.is_completed.is_(False),
                    ProjectMilestone.due_date.is_not(None),
                    ProjectMilestone.due_date <= max_window,
                    ProjectMilestone.due_date >= now - timedelta(days=2),
                )
            )
            .scalars()
            .all()
        )
        m_users = _load_users({m.user_id for m in milestones})
        for m in milestones:
            u = m_users.get(m.user_id)
            if not u or not m.due_date or m.due_date > now + timedelta(hours=24):
                continue
            note = eng.create_notification(
                user=u,
                type="project_milestone",
                title="Project milestone due",
                message=f'Milestone "{m.title}" is due {m.due_date.strftime("%b %d, %Y")}.',
                dedupe_key=f"ms_due:{m.id}:{m.due_date.date().isoformat()}",
            )
            if note:
                counts["milestone_alerts"] += 1

        db.commit()
    return counts


def run_auth_cleanup() -> dict[str, int]:
    """Delete expired or consumed auth tokens and long-expired sessions."""
    factory = get_session_factory()
    cutoff = _utcnow() - timedelta(days=7)
    now = _utcnow()
    with factory() as db:
        s_res = db.execute(delete(UserSession).where(UserSession.expires_at < cutoff))
        r_res = db.execute(
            delete(PasswordResetToken).where(
                (PasswordResetToken.expires_at < now) | (PasswordResetToken.used_at.is_not(None))
            )
        )
        v_res = db.execute(
            delete(EmailVerificationToken).where(
                (EmailVerificationToken.expires_at < now)
                | (EmailVerificationToken.used_at.is_not(None))
            )
        )
        db.commit()
    return {
        "sessions_deleted": int(s_res.rowcount or 0),
        "reset_tokens_deleted": int(r_res.rowcount or 0),
        "verify_tokens_deleted": int(v_res.rowcount or 0),
    }


@celery_app.task(name="app.workers.tasks.dispatch_deadline_reminders")
def dispatch_deadline_reminders() -> dict[str, int]:
    return run_deadline_reminder_scan()


@celery_app.task(name="app.workers.tasks.cleanup_expired_tokens_and_sessions")
def cleanup_expired_tokens_and_sessions() -> dict[str, int]:
    return run_auth_cleanup()


def run_ai_lifeos_automation_scan(settings_override: Settings | None = None) -> dict[str, int]:
    """Idempotent hourly scan for opt-in morning briefings, evening review prompts, and weekly plans."""
    from app.models.ai_lifeos import AIProfile
    from app.schemas.ai_lifeos import WeeklyReviewRequest
    from app.services.ai_lifeos_service import AILifeOSService

    settings = settings_override or get_settings()
    factory = get_session_factory()
    now = _utcnow()
    counts = {"briefings": 0, "evening_prompts": 0, "weekly_plans": 0}

    with factory() as db:
        profiles = list(
            db.execute(
                select(AIProfile).where(
                    AIProfile.ai_enabled.is_(True),
                    (
                        AIProfile.auto_morning_briefing.is_(True)
                        | AIProfile.auto_evening_review.is_(True)
                        | AIProfile.auto_weekly_plan.is_(True)
                    ),
                )
            )
            .scalars()
            .all()
        )
        if not profiles:
            return counts

        users = {
            u.id: u
            for u in db.execute(
                select(User)
                .options(joinedload(User.profile), joinedload(User.preferences))
                .where(
                    User.id.in_([p.user_id for p in profiles]),
                    User.deleted_at.is_(None),
                    User.is_active.is_(True),
                )
            )
            .unique()
            .scalars()
            .all()
        }
        eng = EngagementService(db)
        lifeos = AILifeOSService(db, settings)

        for prof in profiles:
            user = users.get(prof.user_id)
            if not user:
                continue
            tz_name = user.profile.timezone if user.profile else "UTC"
            now_local = now.astimezone(safe_zone(tz_name))
            today_local = now_local.date()

            if prof.auto_morning_briefing:
                target_h = int((prof.morning_briefing_time or "07:30").split(":")[0])
                if now_local.hour == target_h:
                    dedupe = f"ai_briefing:{user.id}:{today_local.isoformat()}"
                    note = eng.create_notification(
                        user=user,
                        type="ai_briefing",
                        title="Morning AI Briefing ready",
                        message="Your proposed daily plan and priorities are ready for review.",
                        dedupe_key=dedupe,
                    )
                    if note:
                        lifeos.planner.generate_plan(
                            user,
                            today_local,
                            reason="Scheduled morning briefing",
                            preserve_approved=True,
                        )
                        counts["briefings"] += 1

            if prof.auto_evening_review:
                target_h = int((prof.evening_review_time or "21:00").split(":")[0])
                if now_local.hour == target_h:
                    dedupe = f"ai_evening:{user.id}:{today_local.isoformat()}"
                    note = eng.create_notification(
                        user=user,
                        type="ai_evening_review",
                        title="Time for your Evening Review",
                        message="Reflect on today's wins, energy, and unfinished tasks so tomorrow stays realistic.",
                        dedupe_key=dedupe,
                    )
                    if note:
                        counts["evening_prompts"] += 1

            if prof.auto_weekly_plan and now_local.weekday() == prof.weekly_plan_day and now_local.hour == 18:
                iso_year, iso_week, _ = today_local.isocalendar()
                dedupe = f"ai_weekly:{user.id}:{iso_year}-W{iso_week:02d}"
                note = eng.create_notification(
                    user=user,
                    type="ai_weekly_plan",
                    title="Weekly AI Plan ready",
                    message="Review upcoming priorities, travel days, and habit targets for the week ahead.",
                    dedupe_key=dedupe,
                )
                if note:
                    lifeos.create_weekly_plan_or_review(user, WeeklyReviewRequest(mode="plan"))
                    counts["weekly_plans"] += 1

        db.commit()
    return counts


@celery_app.task(name="app.workers.tasks.dispatch_ai_lifeos_automation")
def dispatch_ai_lifeos_automation() -> dict[str, int]:
    return run_ai_lifeos_automation_scan()
