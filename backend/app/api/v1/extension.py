"""API routes for Chrome extension tokens, screen time heartbeats, auto-completion rules, and events."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, verify_csrf
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.core.rate_limiter import get_rate_limiter
from app.models.user import User
from app.schemas.extension import (
    AutomationEventResponse,
    AutomationRuleCreateRequest,
    AutomationRuleResponse,
    AutomationRuleUpdateRequest,
    DomainCategoryUpdateRequest,
    ExtensionEventRequest,
    ExtensionHeartbeatRequest,
    ExtensionSyncResultResponse,
    ExtensionSyncStatusResponse,
    ExtensionTokenCreatedResponse,
    ExtensionTokenCreateRequest,
    ExtensionTokenResponse,
    ScreenTimeDailyViewResponse,
    ScreenTimeSummaryResponse,
)
from app.services.extension_service import ExtensionService

router = APIRouter(prefix="/extension", tags=["Browser Extension"])


def get_extension_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError("Missing Bearer extension token.", code="missing_extension_token")
    raw_token = authorization.split(" ", 1)[1].strip()
    user = ExtensionService(db).authenticate_token(raw_token)
    if settings.rate_limit_enabled:
        get_rate_limiter().check(f"ext_sync:{user.id}", limit=60, window_seconds=60)
    return user


# --- Scoped Sync Endpoints (Chrome Extension Bearer Token Auth) ---
@router.get("/sync/status", response_model=ExtensionSyncStatusResponse)
def extension_sync_status(
    user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).get_sync_status(user)


@router.post("/sync/heartbeat", response_model=ExtensionSyncResultResponse)
def extension_heartbeat(
    payload: ExtensionHeartbeatRequest,
    user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).record_heartbeat(user, payload)


@router.post("/sync/event", response_model=ExtensionSyncResultResponse)
def extension_event(
    payload: ExtensionEventRequest,
    user: User = Depends(get_extension_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).record_event(user, payload)


# --- Management Endpoints (Web Session Cookie + CSRF) ---
@router.get("/tokens", response_model=list[ExtensionTokenResponse])
def list_extension_tokens(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).list_tokens(user)


@router.post(
    "/tokens",
    response_model=ExtensionTokenCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_extension_token(
    payload: ExtensionTokenCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).create_token(user, payload.label)


@router.delete(
    "/tokens/{token_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
def revoke_extension_token(
    token_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ExtensionService(db).revoke_token(user, token_id)


@router.get("/rules", response_model=list[AutomationRuleResponse])
def list_automation_rules(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).list_rules(user)


@router.post(
    "/rules",
    response_model=AutomationRuleResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_automation_rule(
    payload: AutomationRuleCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).create_rule(user, payload)


@router.patch(
    "/rules/{rule_id}",
    response_model=AutomationRuleResponse,
    dependencies=[Depends(verify_csrf)],
)
def update_automation_rule(
    rule_id: UUID,
    payload: AutomationRuleUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).update_rule(user, rule_id, payload)


@router.delete(
    "/rules/{rule_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
def delete_automation_rule(
    rule_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ExtensionService(db).delete_rule(user, rule_id)


@router.get("/events", response_model=list[AutomationEventResponse])
def list_automation_events(
    limit: int = Query(default=25, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).list_events(user, limit=limit)


@router.post(
    "/events/{event_id}/approve",
    response_model=AutomationEventResponse,
    dependencies=[Depends(verify_csrf)],
)
def approve_automation_event(
    event_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).approve_event(user, event_id)


@router.post(
    "/events/{event_id}/undo",
    response_model=AutomationEventResponse,
    dependencies=[Depends(verify_csrf)],
)
def undo_automation_event(
    event_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).undo_event(user, event_id)


@router.get("/summary", response_model=ScreenTimeSummaryResponse)
def get_screen_time_summary(
    days: int = Query(default=7, ge=1, le=90),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).get_summary(user, days=days)


@router.get("/daily", response_model=ScreenTimeDailyViewResponse)
def get_screen_time_daily(
    target_date: date | None = Query(default=None, alias="date"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).get_daily_view(user, target_date=target_date)


@router.patch("/domains/category", dependencies=[Depends(verify_csrf)])
def update_screen_time_domain_category(
    payload: DomainCategoryUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ExtensionService(db).update_domain_category(user, payload)
