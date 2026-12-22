"""Aggregated API v1 router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    ai_lifeos,
    analytics,
    auth,
    calendar_planner_focus,
    extension,
    habits_goals,
    health,
    integrations,
    projects,
    tasks,
    trackers,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(trackers.router)
api_router.include_router(projects.router)
api_router.include_router(tasks.router)
api_router.include_router(habits_goals.router)
api_router.include_router(calendar_planner_focus.router)
api_router.include_router(analytics.router)
api_router.include_router(ai_lifeos.router)
api_router.include_router(integrations.router)
api_router.include_router(extension.router)
