"""Authentication request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import validate_password_strength


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)
    accept_terms: bool

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        cleaned = " ".join(v.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("password")
    @classmethod
    def check_password_policy(cls, v: str) -> str:
        issues = validate_password_strength(v)
        if issues:
            raise ValueError(issues[0])
        return v

    @field_validator("accept_terms")
    @classmethod
    def must_accept_terms(cls, v: bool) -> bool:
        if not v:
            raise ValueError("You must accept the Terms of Service and Privacy Policy.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class GoogleAuthRequest(BaseModel):
    id_token: str = Field(min_length=20, max_length=4096)
    remember_me: bool = True


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=1, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password_policy(cls, v: str) -> str:
        issues = validate_password_strength(v)
        if issues:
            raise ValueError(issues[0])
        return v


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class ResendVerificationRequest(BaseModel):
    email: EmailStr | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr | None) -> str | None:
        return str(v).strip().lower() if v else None


class CsrfResponse(BaseModel):
    csrf_token: str


class AuthProvidersResponse(BaseModel):
    email_password: bool = True
    google_oauth: bool
    google_client_id: str | None = None
    smtp_configured: bool


class UserProfileBrief(BaseModel):
    full_name: str
    avatar_url: str | None = None
    job_title: str | None = None
    timezone: str
    bio: str | None = None


class UserPreferencesBrief(BaseModel):
    theme: Literal["system", "light", "dark"]
    email_notifications: bool
    deadline_reminders: bool
    status_change_notifications: bool
    completion_notifications: bool
    reminder_hours_before: int
    week_starts_on: Literal["monday", "sunday"]
    compact_mode: bool
    task_reminders: bool = True
    habit_reminders: bool = True
    goal_deadline_alerts: bool = True
    project_milestone_alerts: bool = True
    focus_completion_notifications: bool = True
    daily_focus_target_minutes: int = 120


class AuthUserResponse(BaseModel):
    id: UUID
    email: str
    email_verified: bool
    auth_provider: Literal["email", "google", "both"]
    has_password: bool
    google_connected: bool
    role: str
    last_login_at: datetime | None = None
    created_at: datetime
    profile: UserProfileBrief
    preferences: UserPreferencesBrief


class AuthSessionResponse(BaseModel):
    user: AuthUserResponse
    csrf_token: str
    email_verification_sent: bool | None = None
    message: str | None = None
