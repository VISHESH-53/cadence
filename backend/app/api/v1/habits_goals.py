"""Habits and Goals REST endpoints (/api/v1/habits, /api/v1/goals)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_auth_context, verify_csrf
from app.core.database import get_db
from app.schemas.common import MessageResponse
from app.schemas.productivity import (
    GoalCreateRequest,
    GoalMilestoneCreateRequest,
    GoalMilestoneResponse,
    GoalMilestoneUpdateRequest,
    GoalProgressCreateRequest,
    GoalResponse,
    GoalUpdateRequest,
    HabitCreateRequest,
    HabitDetailResponse,
    HabitLogRequest,
    HabitResponse,
    HabitUpdateRequest,
)
from app.services.habit_goal_service import GoalService, HabitService

router = APIRouter()


# --- Habits ---
@router.get("/habits", response_model=list[HabitResponse], tags=["Habits"])
def list_habits(
    include_paused: bool = True,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[HabitResponse]:
    return HabitService(db).list_habits(auth.user, include_paused=include_paused)


@router.post(
    "/habits",
    response_model=HabitResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Habits"],
    dependencies=[Depends(verify_csrf)],
)
def create_habit(
    payload: HabitCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> HabitResponse:
    return HabitService(db).create_habit(auth.user, payload)


@router.get("/habits/{habit_id}", response_model=HabitDetailResponse, tags=["Habits"])
def get_habit_detail(
    habit_id: UUID,
    days: int = Query(default=90, ge=7, le=365),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> HabitDetailResponse:
    return HabitService(db).get_habit_detail(auth.user, habit_id, days=days)


@router.patch(
    "/habits/{habit_id}",
    response_model=HabitResponse,
    tags=["Habits"],
    dependencies=[Depends(verify_csrf)],
)
def update_habit(
    habit_id: UUID,
    payload: HabitUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> HabitResponse:
    return HabitService(db).update_habit(auth.user, habit_id, payload)


@router.post(
    "/habits/{habit_id}/log",
    response_model=HabitResponse,
    tags=["Habits"],
    dependencies=[Depends(verify_csrf)],
)
def log_habit(
    habit_id: UUID,
    payload: HabitLogRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> HabitResponse:
    return HabitService(db).log_habit(auth.user, habit_id, payload)


@router.delete(
    "/habits/{habit_id}",
    response_model=MessageResponse,
    tags=["Habits"],
    dependencies=[Depends(verify_csrf)],
)
def delete_habit(
    habit_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    HabitService(db).delete_habit(auth.user, habit_id)
    return MessageResponse(message="Habit deleted.")


# --- Goals ---
@router.get("/goals", response_model=list[GoalResponse], tags=["Goals"])
def list_goals(
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> list[GoalResponse]:
    return GoalService(db).list_goals(auth.user.id)


@router.post(
    "/goals",
    response_model=GoalResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Goals"],
    dependencies=[Depends(verify_csrf)],
)
def create_goal(
    payload: GoalCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> GoalResponse:
    return GoalService(db).create_goal(auth.user, payload)


@router.get("/goals/{goal_id}", response_model=GoalResponse, tags=["Goals"])
def get_goal(
    goal_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> GoalResponse:
    return GoalService(db).get_goal(auth.user.id, goal_id)


@router.patch(
    "/goals/{goal_id}",
    response_model=GoalResponse,
    tags=["Goals"],
    dependencies=[Depends(verify_csrf)],
)
def update_goal(
    goal_id: UUID,
    payload: GoalUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> GoalResponse:
    return GoalService(db).update_goal(auth.user, goal_id, payload)


@router.post(
    "/goals/{goal_id}/progress",
    response_model=GoalResponse,
    tags=["Goals"],
    dependencies=[Depends(verify_csrf)],
)
def log_goal_progress(
    goal_id: UUID,
    payload: GoalProgressCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> GoalResponse:
    return GoalService(db).log_progress(auth.user, goal_id, payload)


@router.post(
    "/goals/{goal_id}/milestones",
    response_model=GoalMilestoneResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Goals"],
    dependencies=[Depends(verify_csrf)],
)
def add_goal_milestone(
    goal_id: UUID,
    payload: GoalMilestoneCreateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> GoalMilestoneResponse:
    return GoalService(db).add_milestone(auth.user, goal_id, payload)


@router.patch(
    "/goals/{goal_id}/milestones/{milestone_id}",
    response_model=GoalMilestoneResponse,
    tags=["Goals"],
    dependencies=[Depends(verify_csrf)],
)
def update_goal_milestone(
    goal_id: UUID,
    milestone_id: UUID,
    payload: GoalMilestoneUpdateRequest,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> GoalMilestoneResponse:
    return GoalService(db).update_milestone(auth.user, goal_id, milestone_id, payload)


@router.delete(
    "/goals/{goal_id}/milestones/{milestone_id}",
    response_model=MessageResponse,
    tags=["Goals"],
    dependencies=[Depends(verify_csrf)],
)
def delete_goal_milestone(
    goal_id: UUID,
    milestone_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    GoalService(db).delete_milestone(auth.user, goal_id, milestone_id)
    return MessageResponse(message="Milestone deleted.")


@router.delete(
    "/goals/{goal_id}",
    response_model=MessageResponse,
    tags=["Goals"],
    dependencies=[Depends(verify_csrf)],
)
def delete_goal(
    goal_id: UUID,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> MessageResponse:
    GoalService(db).delete_goal(auth.user, goal_id)
    return MessageResponse(message="Goal deleted.")
