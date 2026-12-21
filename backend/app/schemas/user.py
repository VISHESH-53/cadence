"""User profile, preferences, password, session, and account deletion schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import validate_password_strength


class UpdateMeRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    job_title: str | None = Field(default=None, max_length=120)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    bio: str | None = Field(default=None, max_length=600)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = " ".join(v.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr | None) -> str | None:
        return str(v).strip().lower() if v else None


class UpdatePasswordRequest(BaseModel):
    current_password: str | None = Field(default=None, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_policy(cls, v: str) -> str:
        issues = validate_password_strength(v)
        if issues:
            raise ValueError(issues[0])
        return v


class UpdatePreferencesRequest(BaseModel):
    theme: Literal["system", "light", "dark"] | None = None
    email_notifications: bool | None = None
    deadline_reminders: bool | None = None
    status_change_notifications: bool | None = None
    completion_notifications: bool | None = None
    reminder_hours_before: int | None = Field(default=None, ge=1, le=168)
    week_starts_on: Literal["monday", "sunday"] | None = None
    compact_mode: bool | None = None
    task_reminders: bool | None = None
    habit_reminders: bool | None = None
    goal_deadline_alerts: bool | None = None
    project_milestone_alerts: bool | None = None
    focus_completion_notifications: bool | None = None
    daily_focus_target_minutes: int | None = Field(default=None, ge=15, le=720)


class DeleteAccountRequest(BaseModel):
    password: str | None = Field(default=None, max_length=128)
    confirmation: str = Field(min_length=1, max_length=64)


class SessionItemResponse(BaseModel):
    id: UUID
    ip_address: str | None = None
    user_agent: str | None = None
    remember_me: bool
    is_current: bool
    last_active_at: datetime
    expires_at: datetime
    created_at: datetime
