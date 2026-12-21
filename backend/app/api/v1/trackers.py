"""Categories, tags, trackers, and progress endpoints (/api/v1)."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, verify_csrf
from app.core.database import get_db
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.tracker import (
    CategoryCreateRequest,
    CategoryResponse,
    CategoryUpdateRequest,
    ProgressCreateRequest,
    ProgressEntryResponse,
    ProgressHistoryResponse,
    TagCreateRequest,
    TagResponse,
    TagUpdateRequest,
    TrackerCreateRequest,
    TrackerResponse,
    TrackerUpdateRequest,
)
from app.services.tracker_service import TrackerService

router = APIRouter(tags=["Trackers"])


# --- Categories ---
@router.get("/categories", response_model=list[CategoryResponse], tags=["Categories"])
def list_categories(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    return TrackerService(db).list_categories(auth.user.id)


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Categories"],
    dependencies=[Depends(verify_csrf)],
)
def create_category(
    payload: CategoryCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    return TrackerService(db).create_category(auth.user.id, payload)


@router.patch(
    "/categories/{category_id}",
    response_model=CategoryResponse,
    tags=["Categories"],
    dependencies=[Depends(verify_csrf)],
)
def update_category(
    category_id: UUID,
    payload: CategoryUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    return TrackerService(db).update_category(auth.user.id, category_id, payload)


@router.delete(
    "/categories/{category_id}",
    response_model=MessageResponse,
    tags=["Categories"],
    dependencies=[Depends(verify_csrf)],
)
def delete_category(
    category_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TrackerService(db).delete_category(auth.user.id, category_id)
    return MessageResponse(message="Category deleted.")


# --- Tags ---
@router.get("/tags", response_model=list[TagResponse], tags=["Tags"])
def list_tags(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[TagResponse]:
    return TrackerService(db).list_tags(auth.user.id)


@router.post(
    "/tags",
    response_model=TagResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Tags"],
    dependencies=[Depends(verify_csrf)],
)
def create_tag(
    payload: TagCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TagResponse:
    return TrackerService(db).create_tag(auth.user.id, payload)


@router.patch(
    "/tags/{tag_id}",
    response_model=TagResponse,
    tags=["Tags"],
    dependencies=[Depends(verify_csrf)],
)
def update_tag(
    tag_id: UUID,
    payload: TagUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TagResponse:
    return TrackerService(db).update_tag(auth.user.id, tag_id, payload)


@router.delete(
    "/tags/{tag_id}",
    response_model=MessageResponse,
    tags=["Tags"],
    dependencies=[Depends(verify_csrf)],
)
def delete_tag(
    tag_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TrackerService(db).delete_tag(auth.user.id, tag_id)
    return MessageResponse(message="Tag deleted.")


# --- Trackers ---
@router.get("/trackers", response_model=PaginatedResponse[TrackerResponse])
def list_trackers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, max_length=120),
    status_filter: Literal["not_started", "in_progress", "paused", "completed", "archived"] | None = Query(
        default=None, alias="status"
    ),
    priority: Literal["low", "medium", "high", "urgent"] | None = None,
    category_id: UUID | None = None,
    tag_id: UUID | None = None,
    archived: bool | None = Query(default=False),
    overdue: bool | None = None,
    sort_by: Literal["created_at", "updated_at", "due_date", "title", "priority", "status", "progress_pct"] = "created_at",
    sort_dir: Literal["asc", "desc"] = "desc",
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TrackerResponse]:
    return TrackerService(db).list_trackers(
        auth.user.id,
        page=page,
        page_size=page_size,
        q=q,
        status=status_filter,
        priority=priority,
        category_id=category_id,
        tag_id=tag_id,
        archived=archived,
        overdue=overdue,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.post(
    "/trackers",
    response_model=TrackerResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_tracker(
    payload: TrackerCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TrackerResponse:
    return TrackerService(db).create_tracker(auth.user, payload)


@router.get("/trackers/{tracker_id}", response_model=TrackerResponse)
def get_tracker(
    tracker_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TrackerResponse:
    return TrackerService(db).get_tracker(auth.user.id, tracker_id)


@router.patch(
    "/trackers/{tracker_id}",
    response_model=TrackerResponse,
    dependencies=[Depends(verify_csrf)],
)
def update_tracker(
    tracker_id: UUID,
    payload: TrackerUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TrackerResponse:
    return TrackerService(db).update_tracker(auth.user, tracker_id, payload)


@router.post(
    "/trackers/{tracker_id}/archive",
    response_model=TrackerResponse,
    dependencies=[Depends(verify_csrf)],
)
def archive_tracker(
    tracker_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TrackerResponse:
    return TrackerService(db).archive_tracker(auth.user, tracker_id)


@router.post(
    "/trackers/{tracker_id}/restore",
    response_model=TrackerResponse,
    dependencies=[Depends(verify_csrf)],
)
def restore_tracker(
    tracker_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TrackerResponse:
    return TrackerService(db).restore_tracker(auth.user, tracker_id)


@router.delete(
    "/trackers/{tracker_id}",
    response_model=MessageResponse,
    dependencies=[Depends(verify_csrf)],
)
def delete_tracker(
    tracker_id: UUID,
    hard: bool = Query(default=False),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TrackerService(db).delete_tracker(auth.user, tracker_id, hard=hard)
    return MessageResponse(message="Tracker permanently deleted." if hard else "Tracker deleted.")


# --- Progress Entries ---
@router.post(
    "/trackers/{tracker_id}/progress",
    status_code=status.HTTP_201_CREATED,
    tags=["Progress"],
    dependencies=[Depends(verify_csrf)],
)
def log_progress(
    tracker_id: UUID,
    payload: ProgressCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> dict[str, ProgressEntryResponse | TrackerResponse]:
    entry, tracker = TrackerService(db).log_progress(auth.user, tracker_id, payload)
    return {"entry": entry, "tracker": tracker}


@router.get(
    "/trackers/{tracker_id}/progress",
    response_model=ProgressHistoryResponse,
    tags=["Progress"],
)
def get_progress_history(
    tracker_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ProgressHistoryResponse:
    return TrackerService(db).get_progress_history(
        auth.user.id, tracker_id, page=page, page_size=page_size
    )


@router.delete(
    "/trackers/{tracker_id}/progress/{entry_id}",
    response_model=TrackerResponse,
    tags=["Progress"],
    dependencies=[Depends(verify_csrf)],
)
def delete_progress_entry(
    tracker_id: UUID,
    entry_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TrackerResponse:
    return TrackerService(db).delete_progress_entry(auth.user, tracker_id, entry_id)
