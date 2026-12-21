"""Dashboard, analytics, activity log, and notification endpoints (/api/v1)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, verify_csrf
from app.core.database import get_db
from app.schemas.analytics import AnalyticsResponse, DashboardResponse
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.engagement import (
    ActivityLogResponse,
    NotificationListResponse,
    NotificationResponse,
    NotificationUpdateRequest,
)
from app.services.analytics_service import AnalyticsService
from app.services.engagement_service import EngagementService

router = APIRouter()


@router.get("/dashboard", response_model=DashboardResponse, tags=["Dashboard"])
def get_dashboard(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    return AnalyticsService(db).get_dashboard(auth.user.id)


@router.get("/analytics", response_model=AnalyticsResponse, tags=["Analytics"])
def get_analytics(
    range_key: Literal["7d", "30d", "90d", "1y"] = Query(default="30d", alias="range"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    return AnalyticsService(db).get_analytics(auth.user.id, range_key=range_key)


@router.get("/activity", response_model=PaginatedResponse[ActivityLogResponse], tags=["Activity"])
def list_activity(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    action: str | None = Query(default=None, max_length=64),
    tracker_id: UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ActivityLogResponse]:
    return EngagementService(db).list_activity(
        auth.user.id,
        page=page,
        page_size=page_size,
        action=action,
        tracker_id=tracker_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/notifications", response_model=NotificationListResponse, tags=["Notifications"])
def list_notifications(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    unread_only: bool = False,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> NotificationListResponse:
    return EngagementService(db).list_notifications(
        auth.user.id, page=page, page_size=page_size, unread_only=unread_only
    )


@router.patch(
    "/notifications/{notification_id}",
    response_model=NotificationResponse,
    tags=["Notifications"],
    dependencies=[Depends(verify_csrf)],
)
def update_notification(
    notification_id: UUID,
    payload: NotificationUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    return EngagementService(db).update_notification(
        auth.user.id, notification_id, is_read=payload.is_read
    )


@router.post(
    "/notifications/read-all",
    response_model=MessageResponse,
    tags=["Notifications"],
    dependencies=[Depends(verify_csrf)],
)
def mark_all_notifications_read(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    count = EngagementService(db).mark_all_read(auth.user.id)
    return MessageResponse(message=f"Marked {count} notification(s) as read.")


@router.delete(
    "/notifications/{notification_id}",
    response_model=MessageResponse,
    tags=["Notifications"],
    dependencies=[Depends(verify_csrf)],
)
def delete_notification(
    notification_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    EngagementService(db).delete_notification(auth.user.id, notification_id)
    return MessageResponse(message="Notification deleted.")
