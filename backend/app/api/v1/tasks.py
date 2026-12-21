"""Advanced tasks, subtasks, dependencies, comments, occurrences, templates, and saved filters endpoints."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, verify_csrf
from app.core.database import get_db
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.productivity import (
    SavedFilterCreateRequest,
    SavedFilterResponse,
    SubtaskCreateRequest,
    SubtaskResponse,
    SubtaskUpdateRequest,
    TaskBulkDeleteRequest,
    TaskBulkUpdateRequest,
    TaskCommentCreateRequest,
    TaskCommentResponse,
    TaskCreateRequest,
    TaskOccurrenceResponse,
    TaskReorderRequest,
    TaskResponse,
    TaskTemplateCreateRequest,
    TaskTemplateResponse,
    TaskUpdateRequest,
)
from app.services.project_task_service import TaskService

router = APIRouter(prefix="/tasks", tags=["Tasks"])


class _DependencyBody(BaseModel):
    depends_on_task_id: UUID


class _OccurrenceToggleBody(BaseModel):
    done: bool


# Templates & Saved Filters placed BEFORE /{task_id} to avoid route shadowing
@router.get("/templates", response_model=list[TaskTemplateResponse])
def list_templates(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[TaskTemplateResponse]:
    return TaskService(db).list_templates(auth.user.id)


@router.post(
    "/templates",
    response_model=TaskTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_template(
    payload: TaskTemplateCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskTemplateResponse:
    return TaskService(db).create_template(auth.user, payload)


@router.post(
    "/templates/{template_id}/instantiate",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def instantiate_template(
    template_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).create_task_from_template(auth.user, template_id)


@router.delete("/templates/{template_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_template(
    template_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TaskService(db).delete_template(auth.user.id, template_id)
    return MessageResponse(message="Template deleted.")


@router.get("/filters", response_model=list[SavedFilterResponse])
def list_saved_filters(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[SavedFilterResponse]:
    return TaskService(db).list_saved_filters(auth.user.id)


@router.post(
    "/filters",
    response_model=SavedFilterResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_saved_filter(
    payload: SavedFilterCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> SavedFilterResponse:
    return TaskService(db).create_saved_filter(auth.user.id, payload)


@router.delete("/filters/{filter_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_saved_filter(
    filter_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TaskService(db).delete_saved_filter(auth.user.id, filter_id)
    return MessageResponse(message="Filter deleted.")


@router.post("/bulk-update", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def bulk_update_tasks(
    payload: TaskBulkUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    count = TaskService(db).bulk_update(auth.user, payload)
    return MessageResponse(message=f"Updated {count} task(s).")


@router.post("/bulk-delete", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def bulk_delete_tasks(
    payload: TaskBulkDeleteRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    count = TaskService(db).bulk_delete(auth.user, payload)
    return MessageResponse(message=f"Deleted {count} task(s).")


@router.post("/reorder", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def reorder_tasks(
    payload: TaskReorderRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TaskService(db).reorder(auth.user, payload.ordered_ids)
    return MessageResponse(message="Tasks reordered.")


# Core Task CRUD
@router.get("", response_model=PaginatedResponse[TaskResponse])
def list_tasks(
    view: Literal["all", "active", "inbox", "today", "upcoming", "completed", "overdue"] = "all",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    q: str | None = Query(default=None, max_length=120),
    status_filter: Literal["inbox", "todo", "in_progress", "blocked", "done"] | None = Query(default=None, alias="status"),
    priority: Literal["low", "medium", "high", "urgent"] | None = None,
    project_id: UUID | None = None,
    category_id: UUID | None = None,
    sort_by: Literal["sort_order", "created_at", "due_at", "priority", "title", "status"] = "sort_order",
    sort_dir: Literal["asc", "desc"] = "asc",
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TaskResponse]:
    return TaskService(db).list_tasks(
        auth.user,
        view=view,
        page=page,
        page_size=page_size,
        q=q,
        status=status_filter,
        priority=priority,
        project_id=project_id,
        category_id=category_id,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_task(
    payload: TaskCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).create_task(auth.user, payload)


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).get_task(auth.user.id, task_id)


@router.patch("/{task_id}", response_model=TaskResponse, dependencies=[Depends(verify_csrf)])
def update_task(
    task_id: UUID,
    payload: TaskUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).update_task(auth.user, task_id, payload)


@router.delete("/{task_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_task(
    task_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TaskService(db).delete_task(auth.user, task_id)
    return MessageResponse(message="Task deleted.")


@router.post(
    "/{task_id}/duplicate",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def duplicate_task(
    task_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).duplicate_task(auth.user, task_id)


# Subtasks
@router.post(
    "/{task_id}/subtasks",
    response_model=SubtaskResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def add_subtask(
    task_id: UUID,
    payload: SubtaskCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> SubtaskResponse:
    return TaskService(db).add_subtask(auth.user, task_id, payload)


@router.patch(
    "/{task_id}/subtasks/{subtask_id}",
    response_model=SubtaskResponse,
    dependencies=[Depends(verify_csrf)],
)
def update_subtask(
    task_id: UUID,
    subtask_id: UUID,
    payload: SubtaskUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> SubtaskResponse:
    return TaskService(db).update_subtask(auth.user, task_id, subtask_id, payload)


@router.delete(
    "/{task_id}/subtasks/{subtask_id}",
    response_model=MessageResponse,
    dependencies=[Depends(verify_csrf)],
)
def delete_subtask(
    task_id: UUID,
    subtask_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TaskService(db).delete_subtask(auth.user, task_id, subtask_id)
    return MessageResponse(message="Subtask deleted.")


# Dependencies
@router.post("/{task_id}/dependencies", response_model=TaskResponse, dependencies=[Depends(verify_csrf)])
def add_dependency(
    task_id: UUID,
    payload: _DependencyBody,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).add_dependency(auth.user, task_id, payload.depends_on_task_id)


@router.delete(
    "/{task_id}/dependencies/{depends_on_id}",
    response_model=TaskResponse,
    dependencies=[Depends(verify_csrf)],
)
def remove_dependency(
    task_id: UUID,
    depends_on_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskResponse:
    return TaskService(db).remove_dependency(auth.user, task_id, depends_on_id)


# Comments
@router.post(
    "/{task_id}/comments",
    response_model=TaskCommentResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def add_comment(
    task_id: UUID,
    payload: TaskCommentCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskCommentResponse:
    return TaskService(db).add_comment(auth.user, task_id, payload)


@router.delete(
    "/{task_id}/comments/{comment_id}",
    response_model=MessageResponse,
    dependencies=[Depends(verify_csrf)],
)
def delete_comment(
    task_id: UUID,
    comment_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    TaskService(db).delete_comment(auth.user, task_id, comment_id)
    return MessageResponse(message="Comment deleted.")


# Recurring task occurrences
@router.patch(
    "/{task_id}/occurrences/{occurrence_id}",
    response_model=TaskOccurrenceResponse,
    dependencies=[Depends(verify_csrf)],
)
def toggle_occurrence(
    task_id: UUID,
    occurrence_id: UUID,
    payload: _OccurrenceToggleBody,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> TaskOccurrenceResponse:
    return TaskService(db).toggle_occurrence(auth.user, task_id, occurrence_id, payload.done)
