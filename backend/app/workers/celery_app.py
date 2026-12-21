"""Celery application configuration and Beat schedule."""

from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "cadence",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "scan-upcoming-deadlines-hourly": {
            "task": "app.workers.tasks.dispatch_deadline_reminders",
            "schedule": crontab(minute=0),
        },
        "cleanup-expired-auth-artifacts-daily": {
            "task": "app.workers.tasks.cleanup_expired_tokens_and_sessions",
            "schedule": crontab(hour=3, minute=30),
        },
        "ai-lifeos-hourly-automation": {
            "task": "app.workers.tasks.dispatch_ai_lifeos_automation",
            "schedule": crontab(minute=5),
        },
    },
)
