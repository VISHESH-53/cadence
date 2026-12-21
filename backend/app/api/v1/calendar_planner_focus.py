"""Calendar, My Day daily planner, Focus timer, Global search, and Extended analytics endpoints."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, verify_csrf
from app.core.database import get_db
from app.schemas.common import MessageResponse
from app.schemas.productivity import (
    CalendarEventCreateRequest,
    CalendarEventUpdateRequest,
    CalendarItemResponse,
    DailyPlanResponse,
    DailyPlanUpdateRequest,
    ExtendedAnalyticsResponse,
    FocusActionRequest,
    FocusAnalyticsResponse,
    FocusSessionResponse,
    FocusStartRequest,
    GlobalSearchResponse,
)
from app.services.calendar_planner_focus_service import (
    CalendarService,
    DailyPlannerService,
    FocusService,
)
from app.services.productivity_insights_service import (
    ExtendedAnalyticsService,
    GlobalSearchService,
)

router = APIRouter()


# --- Calendar ---
@router.get("/calendar/feed", response_model=list[CalendarItemResponse], tags=["Calendar"])
def calendar_feed(
    start: datetime,
    end: datetime,
    include_habits: bool = True,
    include_tasks: bool = True,
    include_focus: bool = True,
    include_milestones: bool = True,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[CalendarItemResponse]:
    return CalendarService(db).get_unified_feed(
        auth.user,
        start_at=start,
        end_at=end,
        include_habits=include_habits,
        include_tasks=include_tasks,
        include_focus=include_focus,
        include_milestones=include_milestones,
    )


@router.post(
    "/calendar/events",
    response_model=CalendarItemResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Calendar"],
    dependencies=[Depends(verify_csrf)],
)
def create_event(
    payload: CalendarEventCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> CalendarItemResponse:
    return CalendarService(db).create_event(auth.user, payload)


@router.patch(
    "/calendar/events/{event_id}",
    response_model=CalendarItemResponse,
    tags=["Calendar"],
    dependencies=[Depends(verify_csrf)],
)
def update_event(
    event_id: UUID,
    payload: CalendarEventUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> CalendarItemResponse:
    return CalendarService(db).update_event(auth.user, event_id, payload)


@router.delete(
    "/calendar/events/{event_id}",
    response_model=MessageResponse,
    tags=["Calendar"],
    dependencies=[Depends(verify_csrf)],
)
def delete_event(
    event_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    CalendarService(db).delete_event(auth.user, event_id)
    return MessageResponse(message="Event deleted.")


# --- My Day ---
@router.get("/my-day", response_model=DailyPlanResponse, tags=["My Day"])
def get_my_day(
    plan_date: date | None = Query(default=None, alias="date"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> DailyPlanResponse:
    return DailyPlannerService(db).get_my_day(auth.user, target_date=plan_date)


@router.patch("/my-day", response_model=DailyPlanResponse, tags=["My Day"], dependencies=[Depends(verify_csrf)])
def update_my_day(
    payload: DailyPlanUpdateRequest,
    plan_date: date | None = Query(default=None, alias="date"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> DailyPlanResponse:
    from app.core.timezone_utils import user_today

    target = plan_date or user_today(auth.user.profile.timezone if auth.user.profile else "UTC")
    return DailyPlannerService(db).update_my_day(auth.user, target, payload)


# --- Focus Sessions ---
@router.get("/focus/active", response_model=FocusSessionResponse | None, tags=["Focus"])
def get_active_focus(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FocusSessionResponse | None:
    return FocusService(db).get_active(auth.user.id)


@router.get("/focus/history", response_model=list[FocusSessionResponse], tags=["Focus"])
def get_focus_history(
    limit: int = Query(default=40, ge=1, le=200),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[FocusSessionResponse]:
    return FocusService(db).history(auth.user.id, limit=limit)


@router.get("/focus/analytics", response_model=FocusAnalyticsResponse, tags=["Focus"])
def get_focus_analytics(
    days: int = Query(default=30, ge=7, le=365),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FocusAnalyticsResponse:
    return FocusService(db).analytics(auth.user, days=days)


@router.post(
    "/focus/start",
    response_model=FocusSessionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Focus"],
    dependencies=[Depends(verify_csrf)],
)
def start_focus(
    payload: FocusStartRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FocusSessionResponse:
    return FocusService(db).start(auth.user, payload)


@router.post("/focus/{session_id}/pause", response_model=FocusSessionResponse, tags=["Focus"], dependencies=[Depends(verify_csrf)])
def pause_focus(
    session_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FocusSessionResponse:
    return FocusService(db).pause(auth.user, session_id)


@router.post("/focus/{session_id}/resume", response_model=FocusSessionResponse, tags=["Focus"], dependencies=[Depends(verify_csrf)])
def resume_focus(
    session_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FocusSessionResponse:
    return FocusService(db).resume(auth.user, session_id)


@router.post("/focus/{session_id}/interrupt", response_model=FocusSessionResponse, tags=["Focus"], dependencies=[Depends(verify_csrf)])
def interrupt_focus(
    session_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FocusSessionResponse:
    return FocusService(db).interrupt(auth.user, session_id)


@router.post("/focus/{session_id}/complete", response_model=FocusSessionResponse, tags=["Focus"], dependencies=[Depends(verify_csrf)])
def complete_focus(
    session_id: UUID,
    payload: FocusActionRequest = FocusActionRequest(),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FocusSessionResponse:
    return FocusService(db).finish(auth.user, session_id, payload, completed=True)


@router.post("/focus/{session_id}/stop", response_model=FocusSessionResponse, tags=["Focus"], dependencies=[Depends(verify_csrf)])
def stop_focus(
    session_id: UUID,
    payload: FocusActionRequest = FocusActionRequest(),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> FocusSessionResponse:
    return FocusService(db).finish(auth.user, session_id, payload, completed=False)


# --- Global Search & Extended Analytics ---
@router.get("/search", response_model=GlobalSearchResponse, tags=["Search"])
def global_search(
    q: str = Query(default="", max_length=120),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> GlobalSearchResponse:
    return GlobalSearchService(db).search(auth.user.id, q)


@router.get("/analytics/extended", response_model=ExtendedAnalyticsResponse, tags=["Analytics"])
def extended_analytics(
    date_from: date | None = None,
    date_to: date | None = None,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ExtendedAnalyticsResponse:
    return ExtendedAnalyticsService(db).get_overview(auth.user, date_from=date_from, date_to=date_to)
