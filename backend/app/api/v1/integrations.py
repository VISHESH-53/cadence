"""Platform integrations & growth routes: cron tick, Google Calendar sync, Push, Share links, CSV import, export, energy insights."""

from __future__ import annotations

import csv
import io
import secrets
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from urllib.parse import urlencode
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, File, Header, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, verify_csrf
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.email import EmailService
from app.core.encryption import decrypt_sensitive_text, encrypt_sensitive_text
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.core.security import constant_time_equals
from app.core.timezone_utils import compute_habit_streaks, safe_zone, user_today
from app.models.ai_lifeos import AIProfile, AIReview
from app.models.calendar import CalendarEvent
from app.models.goal import Goal
from app.models.habit import Habit, HabitLog
from app.models.integrations import (
    GoogleCalendarConnection,
    PushSubscription,
    SharedProgressLink,
)
from app.models.planner import FocusSession
from app.models.project import Project
from app.models.task import Task
from app.models.tracker import Tracker
from app.models.user import User
from app.schemas.common import MessageResponse
from app.workers.tasks import run_ai_lifeos_automation_scan, run_deadline_reminder_scan

router = APIRouter()


def _utcnow() -> datetime:
    return datetime.now(UTC)


# --- 1. Free Scheduled Automation Cron Endpoint ---
@router.post("/internal/cron/tick", tags=["Internal"])
def cron_tick(
    x_cron_secret: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Protected hourly trigger for free GitHub Actions / external cron (replaces paid Celery Beat)."""
    if not settings.cron_secret or not constant_time_equals(x_cron_secret, settings.cron_secret):
        raise ForbiddenError("Invalid or unconfigured cron secret.", code="invalid_cron_secret")

    reminders = run_deadline_reminder_scan(settings)
    automation = run_ai_lifeos_automation_scan(settings)

    # Send weekly HTML digest emails on Sunday 18:00 local hour if SMTP configured
    digests_sent = 0
    if settings.smtp_configured or settings.environment == "testing":
        email_svc = EmailService(settings)
        now = _utcnow()
        profiles = list(
            db.execute(select(AIProfile).where(AIProfile.auto_weekly_plan.is_(True))).scalars().all()
        )
        for prof in profiles:
            user = db.execute(select(User).where(User.id == prof.user_id, User.deleted_at.is_(None))).scalar_one_or_none()
            if not user or not user.preferences or not user.preferences.email_notifications:
                continue
            tz_name = user.profile.timezone if user.profile else "UTC"
            now_local = now.astimezone(safe_zone(tz_name))
            if now_local.weekday() == prof.weekly_plan_day and now_local.hour == 18:
                res = _send_user_weekly_digest(db, user, email_svc, settings)
                if res:
                    digests_sent += 1

    return {"status": "ok", "reminders": reminders, "automation": automation, "weekly_digests_sent": digests_sent}


def _send_user_weekly_digest(db: Session, user: User, email_svc: EmailService, settings: Settings) -> bool:
    tz_name = user.profile.timezone if user.profile else "UTC"
    tz = safe_zone(tz_name)
    today_local = user_today(tz_name)
    start = today_local - timedelta(days=6)
    s_utc = datetime.combine(start, time.min, tzinfo=tz).astimezone(UTC)
    e_utc = datetime.combine(today_local + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)

    done_cnt = int(
        db.execute(
            select(func.count(Task.id)).where(
                Task.user_id == user.id,
                Task.deleted_at.is_(None),
                Task.completed_at >= s_utc,
                Task.completed_at < e_utc,
            )
        ).scalar()
        or 0
    )
    focus_secs = int(
        db.execute(
            select(func.coalesce(func.sum(FocusSession.actual_seconds), 0)).where(
                FocusSession.user_id == user.id,
                FocusSession.started_at >= s_utc,
                FocusSession.started_at < e_utc,
            )
        ).scalar()
        or 0
    )
    habit_done = int(
        db.execute(
            select(func.count(HabitLog.id)).where(
                HabitLog.user_id == user.id,
                HabitLog.log_date >= start,
                HabitLog.log_date <= today_local,
                HabitLog.completed.is_(True),
            )
        ).scalar()
        or 0
    )
    upcoming = list(
        db.execute(
            select(Task.title)
            .where(Task.user_id == user.id, Task.deleted_at.is_(None), Task.status != "done")
            .order_by(Task.due_at.asc().nulls_last())
            .limit(5)
        )
        .scalars()
        .all()
    )
    focus_mins = round(focus_secs / 60)
    return email_svc.send_weekly_digest(
        to=user.email,
        full_name=user.profile.full_name if user.profile else user.email,
        period_label=f"{start.strftime('%b %d')} – {today_local.strftime('%b %d')}",
        summary_text=(
            f"Over the past 7 days you completed {done_cnt} task(s), logged {habit_done} habit check-in(s), "
            f"and focused for {focus_mins} minutes."
        ),
        stats={"Tasks done": done_cnt, "Habit check-ins": habit_done, "Focus": f"{focus_mins}m"},
        priorities=list(upcoming),
    )


@router.post("/ai/reviews/weekly/send-email", response_model=MessageResponse, tags=["AI LifeOS"], dependencies=[Depends(verify_csrf)])
def send_weekly_digest_now(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    sent = _send_user_weekly_digest(db, user, EmailService(settings), settings)
    if not sent:
        return MessageResponse(message="Weekly digest could not be sent (check SMTP configuration on the server).")
    return MessageResponse(message=f"Weekly digest email sent to {user.email}.")


# --- 2. 2-Way Google Calendar Sync ---
class GCalCallbackRequest(BaseModel):
    code: str = Field(min_length=4, max_length=2000)
    redirect_uri: str = Field(min_length=8, max_length=500)


@router.get("/integrations/google-calendar/status", tags=["Integrations"])
def gcal_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    conn = db.execute(
        select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user.id)
    ).scalar_one_or_none()
    return {
        "configured": settings.google_calendar_configured,
        "connected": conn is not None,
        "calendar_id": conn.calendar_id if conn else None,
        "last_synced_at": conn.last_synced_at.isoformat() if (conn and conn.last_synced_at) else None,
    }


@router.get("/integrations/google-calendar/auth-url", tags=["Integrations"])
def gcal_auth_url(
    redirect_uri: str = Query(..., min_length=8, max_length=500),
    settings: Settings = Depends(get_settings),
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    if not settings.google_calendar_configured:
        raise BadRequestError(
            "Google Calendar sync requires GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET on the server.",
            code="google_calendar_unconfigured",
        )
    params = urlencode(
        {
            "client_id": settings.google_client_id or "",
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "https://www.googleapis.com/auth/calendar.events",
            "access_type": "offline",
            "prompt": "consent",
            "state": str(user.id),
        }
    )
    return {"auth_url": f"https://accounts.google.com/o/oauth2/v2/auth?{params}"}


@router.post("/integrations/google-calendar/callback", tags=["Integrations"], dependencies=[Depends(verify_csrf)])
def gcal_callback(
    payload: GCalCallbackRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    if not settings.google_calendar_configured:
        raise BadRequestError("Google Calendar sync is not configured.", code="google_calendar_unconfigured")
    try:
        with httpx.Client(timeout=15.0) as client:
            res = client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": payload.code,
                    "client_id": settings.google_client_id or "",
                    "client_secret": settings.google_client_secret or "",
                    "redirect_uri": payload.redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            res.raise_for_status()
            tok = res.json()
    except Exception as exc:
        raise BadRequestError("Could not exchange Google Calendar authorization code.", code="gcal_token_error") from exc

    conn = db.execute(
        select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user.id)
    ).scalar_one_or_none()
    if conn is None:
        conn = GoogleCalendarConnection(user_id=user.id)
        db.add(conn)
    conn.encrypted_access_token = encrypt_sensitive_text(tok.get("access_token"), settings)
    if tok.get("refresh_token"):
        conn.encrypted_refresh_token = encrypt_sensitive_text(tok.get("refresh_token"), settings)
    expires_in = int(tok.get("expires_in") or 3600)
    conn.token_expires_at = _utcnow() + timedelta(seconds=expires_in)
    conn.sync_enabled = True
    db.commit()
    return {"connected": True}


def _refresh_gcal_access_token(
    conn: GoogleCalendarConnection, db: Session, settings: Settings
) -> str:
    access = decrypt_sensitive_text(conn.encrypted_access_token, settings)
    if access and conn.token_expires_at and conn.token_expires_at > _utcnow() + timedelta(minutes=2):
        return access
    refresh = decrypt_sensitive_text(conn.encrypted_refresh_token, settings)
    if not refresh or not settings.google_calendar_configured:
        raise BadRequestError("Google Calendar session expired; reconnect in Settings.", code="gcal_reconnect_required")
    with httpx.Client(timeout=15.0) as client:
        res = client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "refresh_token": refresh,
                "client_id": settings.google_client_id or "",
                "client_secret": settings.google_client_secret or "",
                "grant_type": "refresh_token",
            },
        )
        res.raise_for_status()
        tok = res.json()
    new_access = str(tok["access_token"])
    conn.encrypted_access_token = encrypt_sensitive_text(new_access, settings)
    conn.token_expires_at = _utcnow() + timedelta(seconds=int(tok.get("expires_in") or 3600))
    db.commit()
    return new_access


@router.post("/integrations/google-calendar/sync", tags=["Integrations"], dependencies=[Depends(verify_csrf)])
def gcal_sync(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    conn = db.execute(
        select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user.id)
    ).scalar_one_or_none()
    if conn is None:
        raise BadRequestError("Google Calendar is not connected.", code="gcal_not_connected")
    access_token = _refresh_gcal_access_token(conn, db, settings)
    time_min = (_utcnow() - timedelta(days=1)).isoformat()
    time_max = (_utcnow() + timedelta(days=30)).isoformat()
    try:
        with httpx.Client(timeout=20.0) as client:
            res = client.get(
                f"https://www.googleapis.com/calendar/v3/calendars/{conn.calendar_id}/events",
                headers={"Authorization": f"Bearer {access_token}"},
                params={"singleEvents": "true", "orderBy": "startTime", "timeMin": time_min, "timeMax": time_max, "maxResults": 100},
            )
            res.raise_for_status()
            items = res.json().get("items") or []
    except Exception as exc:
        raise BadRequestError("Could not fetch events from Google Calendar.", code="gcal_sync_failed") from exc

    imported = 0
    updated = 0
    for item in items:
        ext_id = str(item.get("id") or "")
        if not ext_id or item.get("status") == "cancelled":
            continue
        start_obj = item.get("start") or {}
        end_obj = item.get("end") or {}
        all_day = "date" in start_obj and "dateTime" not in start_obj
        try:
            if all_day:
                s_dt = datetime.combine(date.fromisoformat(start_obj["date"]), time.min, tzinfo=UTC)
                e_dt = datetime.combine(date.fromisoformat(end_obj["date"]), time.min, tzinfo=UTC)
            else:
                s_dt = datetime.fromisoformat(start_obj["dateTime"].replace("Z", "+00:00")).astimezone(UTC)
                e_dt = datetime.fromisoformat(end_obj["dateTime"].replace("Z", "+00:00")).astimezone(UTC)
        except Exception:
            continue
        title = str(item.get("summary") or "Google Calendar Event")[:200]
        existing = db.execute(
            select(CalendarEvent).where(
                CalendarEvent.user_id == user.id,
                CalendarEvent.external_source == "google",
                CalendarEvent.external_id == ext_id,
            )
        ).scalar_one_or_none()
        if existing:
            existing.title = title
            existing.start_at = s_dt
            existing.end_at = e_dt
            existing.all_day = all_day
            existing.description = item.get("description")
            updated += 1
        else:
            db.add(
                CalendarEvent(
                    user_id=user.id,
                    title=title,
                    description=item.get("description"),
                    event_type="event",
                    color="blue",
                    timezone=user.profile.timezone if user.profile else "UTC",
                    start_at=s_dt,
                    end_at=e_dt,
                    all_day=all_day,
                    external_source="google",
                    external_id=ext_id,
                )
            )
            imported += 1

    conn.last_synced_at = _utcnow()
    db.commit()
    return {"imported": imported, "updated": updated, "last_synced_at": conn.last_synced_at.isoformat()}


@router.delete("/integrations/google-calendar", response_model=MessageResponse, tags=["Integrations"], dependencies=[Depends(verify_csrf)])
def gcal_disconnect(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conn = db.execute(
        select(GoogleCalendarConnection).where(GoogleCalendarConnection.user_id == user.id)
    ).scalar_one_or_none()
    if conn:
        db.delete(conn)
        db.commit()
    return MessageResponse(message="Google Calendar disconnected.")


# --- 3. Web Push Subscriptions ---
class PushSubscribeRequest(BaseModel):
    endpoint: str = Field(min_length=10, max_length=2000)
    p256dh: str = Field(min_length=10, max_length=255)
    auth: str = Field(min_length=6, max_length=120)


@router.get("/notifications/push/vapid-key", tags=["Notifications"])
def get_vapid_key(settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    return {"configured": settings.push_configured, "public_key": settings.vapid_public_key if settings.push_configured else None}


@router.post("/notifications/push/subscribe", response_model=MessageResponse, tags=["Notifications"], dependencies=[Depends(verify_csrf)])
def push_subscribe(
    payload: PushSubscribeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.execute(
        select(PushSubscription).where(
            PushSubscription.user_id == user.id, PushSubscription.endpoint == payload.endpoint
        )
    ).scalar_one_or_none()
    if existing:
        existing.p256dh = payload.p256dh
        existing.auth = payload.auth
    else:
        db.add(
            PushSubscription(
                user_id=user.id, endpoint=payload.endpoint, p256dh=payload.p256dh, auth=payload.auth
            )
        )
    db.commit()
    return MessageResponse(message="Push notifications registered.")


@router.delete("/notifications/push/unsubscribe", response_model=MessageResponse, tags=["Notifications"], dependencies=[Depends(verify_csrf)])
def push_unsubscribe(
    endpoint: str = Query(..., min_length=10),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.execute(
        select(PushSubscription).where(
            PushSubscription.user_id == user.id, PushSubscription.endpoint == endpoint
        )
    ).scalar_one_or_none()
    if row:
        db.delete(row)
        db.commit()
    return MessageResponse(message="Push subscription removed.")


# --- 4. Energy vs Productivity Insights ---
@router.get("/analytics/energy-insights", tags=["Analytics"])
def get_energy_insights(
    days: int = Query(default=30, ge=7, le=180),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tz_name = user.profile.timezone if user.profile else "UTC"
    tz = safe_zone(tz_name)
    today_local = user_today(tz_name)
    start_d = today_local - timedelta(days=days - 1)
    start_utc = datetime.combine(start_d, time.min, tzinfo=tz).astimezone(UTC)

    reviews = list(
        db.execute(
            select(AIReview).where(
                AIReview.user_id == user.id,
                AIReview.review_type == "evening_review",
                AIReview.period_start >= start_d,
            )
        )
        .scalars()
        .all()
    )
    sessions = list(
        db.execute(
            select(FocusSession).where(
                FocusSession.user_id == user.id,
                FocusSession.started_at >= start_utc,
            )
        )
        .scalars()
        .all()
    )

    # Focus distribution by time of day (user local TZ)
    buckets = {"morning": 0, "afternoon": 0, "evening": 0}
    focus_by_date: dict[str, int] = {}
    for s in sessions:
        local_dt = s.started_at.astimezone(tz)
        mins = round((s.actual_seconds or 0) / 60)
        d_key = local_dt.date().isoformat()
        focus_by_date[d_key] = focus_by_date.get(d_key, 0) + mins
        if local_dt.hour < 12:
            buckets["morning"] += mins
        elif local_dt.hour < 17:
            buckets["afternoon"] += mins
        else:
            buckets["evening"] += mins

    series = []
    for r in sorted(reviews, key=lambda x: x.period_start):
        p = r.payload_json or {}
        d_key = r.period_start.isoformat()
        series.append(
            {
                "date": d_key,
                "energy": int(p.get("energy_rating") or 3),
                "focus_minutes": focus_by_date.get(d_key, int(p.get("focus_minutes") or 0)),
                "completed_tasks": len(p.get("completed_tasks") or []),
            }
        )

    best_window = max(buckets, key=lambda k: buckets[k]) if sum(buckets.values()) > 0 else None
    avg_energy = round(sum(pt["energy"] for pt in series) / len(series), 2) if series else None
    recommendation = (
        f"Most of your logged focus happens in the {best_window} ({buckets[best_window]}m). "
        f"Consider aligning your chronotype in My AI Profile accordingly."
        if best_window
        else "Log focus sessions and evening energy ratings to unlock chronotype recommendations."
    )
    return {
        "avg_energy": avg_energy,
        "review_count": len(series),
        "best_focus_window": best_window,
        "focus_by_window": buckets,
        "series": series,
        "recommendation": recommendation,
    }


# --- 5. CSV Task Import & Full Account JSON Export ---
@router.post("/tasks/import-csv", tags=["Tasks"], dependencies=[Depends(verify_csrf)])
async def import_tasks_csv(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise BadRequestError("CSV file must be 2 MB or smaller.", code="file_too_large")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise BadRequestError("CSV must be UTF-8 encoded.", code="invalid_encoding") from exc

    reader = csv.DictReader(io.StringIO(text))
    valid_priorities = {"low", "medium", "high", "urgent"}
    valid_statuses = {"inbox", "todo", "in_progress", "blocked", "done"}
    created = 0
    skipped = 0
    for idx, row in enumerate(reader):
        if idx >= 500:
            break
        title = (row.get("title") or row.get("CONTENT") or row.get("Task") or "").strip()[:200]
        if not title:
            skipped += 1
            continue
        prio = (row.get("priority") or "medium").strip().lower()
        if prio not in valid_priorities:
            prio = "medium"
        st = (row.get("status") or "todo").strip().lower()
        if st not in valid_statuses:
            st = "todo"
        due_at = None
        raw_due = (row.get("due_date") or row.get("DATE") or "").strip()[:10]
        if raw_due:
            try:
                due_at = datetime.combine(date.fromisoformat(raw_due), time(17, 0), tzinfo=UTC)
            except ValueError:
                due_at = None
        est = None
        if (row.get("estimated_minutes") or "").strip().isdigit():
            est = max(5, min(600, int(row["estimated_minutes"])))
        db.add(
            Task(
                user_id=user.id,
                title=title,
                description=(row.get("description") or "").strip() or None,
                priority=prio,
                status=st,
                due_at=due_at,
                estimated_minutes=est,
            )
        )
        created += 1

    db.commit()
    return {"imported": created, "skipped": skipped}


@router.get("/users/me/export", tags=["Users"])
def export_full_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    """Export all user-owned data as portable JSON (no password hashes or tokens)."""
    trackers = list(db.execute(select(Tracker).where(Tracker.user_id == user.id, Tracker.deleted_at.is_(None))).scalars().all())
    goals = list(db.execute(select(Goal).where(Goal.user_id == user.id, Goal.deleted_at.is_(None))).scalars().all())
    habits = list(db.execute(select(Habit).where(Habit.user_id == user.id, Habit.deleted_at.is_(None))).scalars().all())
    projects = list(db.execute(select(Project).where(Project.user_id == user.id, Project.deleted_at.is_(None))).scalars().all())
    tasks = list(db.execute(select(Task).where(Task.user_id == user.id, Task.deleted_at.is_(None))).scalars().all())
    events = list(db.execute(select(CalendarEvent).where(CalendarEvent.user_id == user.id, CalendarEvent.deleted_at.is_(None))).scalars().all())
    return {
        "exported_at": _utcnow().isoformat(),
        "account": {"email": user.email, "full_name": user.profile.full_name if user.profile else "", "timezone": user.profile.timezone if user.profile else "UTC"},
        "trackers": [{"title": t.title, "status": t.status, "priority": t.priority, "progress_pct": float(t.progress_pct), "target_value": float(t.target_value), "current_value": float(t.current_value)} for t in trackers],
        "goals": [{"title": g.title, "status": g.status, "priority": g.priority, "progress_pct": float(g.progress_pct)} for g in goals],
        "habits": [{"name": h.name, "frequency_type": h.frequency_type, "tracking_type": h.tracking_type, "target_value": float(h.target_value)} for h in habits],
        "projects": [{"name": p.name, "status": p.status, "priority": p.priority} for p in projects],
        "tasks": [{"title": t.title, "status": t.status, "priority": t.priority, "due_at": t.due_at.isoformat() if t.due_at else None} for t in tasks],
        "calendar_events": [{"title": e.title, "start_at": e.start_at.isoformat(), "end_at": e.end_at.isoformat()} for e in events],
    }


# --- 6. Accountability Read-Only Share Links ---
class CreateShareLinkRequest(BaseModel):
    label: str = Field(default="Progress snapshot", min_length=1, max_length=120)
    include_goals: bool = True
    include_habits: bool = True
    include_trackers: bool = True
    expires_days: int | None = Field(default=30, ge=1, le=365)


@router.get("/sharing/links", tags=["Sharing"])
def list_share_links(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = list(
        db.execute(
            select(SharedProgressLink)
            .where(SharedProgressLink.user_id == user.id)
            .order_by(SharedProgressLink.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": str(r.id),
            "token": r.token,
            "label": r.label,
            "include_goals": r.include_goals,
            "include_habits": r.include_habits,
            "include_trackers": r.include_trackers,
            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            "is_active": r.is_active,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/sharing/links", status_code=status.HTTP_201_CREATED, tags=["Sharing"], dependencies=[Depends(verify_csrf)])
def create_share_link(
    payload: CreateShareLinkRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tok = secrets.token_urlsafe(24)
    exp = _utcnow() + timedelta(days=payload.expires_days) if payload.expires_days else None
    link = SharedProgressLink(
        user_id=user.id,
        token=tok,
        label=payload.label,
        include_goals=payload.include_goals,
        include_habits=payload.include_habits,
        include_trackers=payload.include_trackers,
        expires_at=exp,
        is_active=True,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return {
        "id": str(link.id),
        "token": link.token,
        "label": link.label,
        "expires_at": link.expires_at.isoformat() if link.expires_at else None,
        "share_path": f"/share/{link.token}",
    }


@router.delete("/sharing/links/{link_id}", response_model=MessageResponse, tags=["Sharing"], dependencies=[Depends(verify_csrf)])
def delete_share_link(
    link_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.execute(
        select(SharedProgressLink).where(
            SharedProgressLink.id == link_id, SharedProgressLink.user_id == user.id
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError("Share link not found.")
    db.delete(row)
    db.commit()
    return MessageResponse(message="Share link revoked.")


@router.get("/public/share/{token}", tags=["Public"])
def get_public_share_snapshot(token: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Read-only public accountability view — strictly exposes chosen non-sensitive progress stats."""
    link = db.execute(
        select(SharedProgressLink).where(
            SharedProgressLink.token == token, SharedProgressLink.is_active.is_(True)
        )
    ).scalar_one_or_none()
    if link is None or (link.expires_at and link.expires_at < _utcnow()):
        raise NotFoundError("This progress link is invalid or has expired.")

    user = db.execute(select(User).where(User.id == link.user_id, User.deleted_at.is_(None))).scalar_one_or_none()
    if user is None:
        raise NotFoundError("This progress link is no longer available.")

    owner_name = (user.profile.full_name.split(" ")[0] if user.profile and user.profile.full_name else "Member")
    tz_name = user.profile.timezone if user.profile else "UTC"
    today_local = user_today(tz_name)
    out: dict[str, Any] = {"label": link.label, "owner_first_name": owner_name, "updated_at": _utcnow().isoformat()}

    if link.include_goals:
        goals = list(db.execute(select(Goal).where(Goal.user_id == user.id, Goal.deleted_at.is_(None))).scalars().all())
        out["goals"] = [{"title": g.title, "progress_pct": float(g.progress_pct), "status": g.status} for g in goals[:12]]
    if link.include_trackers:
        trackers = list(db.execute(select(Tracker).where(Tracker.user_id == user.id, Tracker.deleted_at.is_(None), Tracker.is_archived.is_(False))).scalars().all())
        out["trackers"] = [{"title": t.title, "progress_pct": float(t.progress_pct), "status": t.status} for t in trackers[:12]]
    if link.include_habits:
        habits = list(db.execute(select(Habit).where(Habit.user_id == user.id, Habit.deleted_at.is_(None), Habit.is_paused.is_(False))).scalars().all())
        habit_items = []
        for h in habits[:12]:
            logs = list(db.execute(select(HabitLog).where(HabitLog.habit_id == h.id)).scalars().all())
            completed = {lg.log_date for lg in logs if lg.completed}
            frozen = {lg.log_date for lg in logs if lg.is_freeze}
            cur, longest, pct_30d = compute_habit_streaks(
                completed_dates=completed,
                habit_start=h.start_date,
                today=today_local,
                frequency_type=h.frequency_type,
                interval_days=h.interval_days,
                target_weekdays=list(h.target_weekdays_json or []),
                rest_weekdays=list(h.rest_weekdays_json or []),
                freeze_dates=frozen,
            )
            habit_items.append({"name": h.name, "current_streak": cur, "longest_streak": longest, "completion_30d_pct": pct_30d})
        out["habits"] = habit_items

    return out
