"""Projects and project milestones endpoints (/api/v1/projects)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, verify_csrf
from app.core.database import get_db
from app.schemas.common import MessageResponse
from app.schemas.productivity import (
    ProjectCreateRequest,
    ProjectMilestoneCreate,
    ProjectMilestoneResponse,
    ProjectMilestoneUpdate,
    ProjectResponse,
    ProjectUpdateRequest,
)
from app.services.project_task_service import ProjectService

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    include_archived: bool = False,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[ProjectResponse]:
    return ProjectService(db).list_projects(auth.user.id, include_archived=include_archived)


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_project(
    payload: ProjectCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).create_project(auth.user, payload)


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).get_project(auth.user.id, project_id)


@router.patch("/{project_id}", response_model=ProjectResponse, dependencies=[Depends(verify_csrf)])
def update_project(
    project_id: UUID,
    payload: ProjectUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ProjectResponse:
    return ProjectService(db).update_project(auth.user, project_id, payload)


@router.delete("/{project_id}", response_model=MessageResponse, dependencies=[Depends(verify_csrf)])
def delete_project(
    project_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    ProjectService(db).delete_project(auth.user, project_id)
    return MessageResponse(message="Project deleted.")


@router.post(
    "/{project_id}/milestones",
    response_model=ProjectMilestoneResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def add_milestone(
    project_id: UUID,
    payload: ProjectMilestoneCreate,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ProjectMilestoneResponse:
    return ProjectService(db).add_milestone(auth.user, project_id, payload)


@router.patch(
    "/{project_id}/milestones/{milestone_id}",
    response_model=ProjectMilestoneResponse,
    dependencies=[Depends(verify_csrf)],
)
def update_milestone(
    project_id: UUID,
    milestone_id: UUID,
    payload: ProjectMilestoneUpdate,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> ProjectMilestoneResponse:
    return ProjectService(db).update_milestone(auth.user, project_id, milestone_id, payload)


@router.delete(
    "/{project_id}/milestones/{milestone_id}",
    response_model=MessageResponse,
    dependencies=[Depends(verify_csrf)],
)
def delete_milestone(
    project_id: UUID,
    milestone_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    ProjectService(db).delete_milestone(auth.user, project_id, milestone_id)
    return MessageResponse(message="Milestone deleted.")
