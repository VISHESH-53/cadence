"""Authentication, session rotation, Google OAuth, and token lifecycle service."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.email import EmailService
from app.core.exceptions import (
    AccountLockedError,
    BadRequestError,
    ConflictError,
    ServiceUnavailableError,
    UnauthorizedError,
)
from app.core.security import (
    create_access_token,
    generate_csrf_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    needs_rehash,
    verify_dummy_password,
    verify_password,
)
from app.models.tracker import TrackerCategory
from app.models.user import (
    EmailVerificationToken,
    PasswordResetToken,
    User,
    UserPreference,
    UserProfile,
    UserSession,
)
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AuthUserResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserPreferencesBrief,
    UserProfileBrief,
)
from app.services.engagement_service import EngagementService

logger = logging.getLogger(__name__)

DEFAULT_CATEGORIES = (
    ("Product & Engineering", "product-engineering", "blue", "Shipping features, technical tasks, and system work"),
    ("Personal Goals", "personal-goals", "emerald", "Long-term personal objectives and habits"),
    ("Learning & Growth", "learning-growth", "violet", "Courses, reading, certifications, and research"),
    ("Operations", "operations", "amber", "Planning, reviews, finances, and recurring workflows"),
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "category"


@dataclass
class IssuedTokens:
    access_token: str
    refresh_token: str
    csrf_token: str
    session_id: uuid.UUID
    refresh_max_age: int
    access_max_age: int


def serialize_auth_user(user: User) -> AuthUserResponse:
    """Serialize ORM User to public AuthUserResponse without sensitive fields."""
    profile = user.profile
    prefs = user.preferences
    return AuthUserResponse(
        id=user.id,
        email=user.email,
        email_verified=user.email_verified_at is not None,
        auth_provider=user.auth_provider,  # type: ignore[arg-type]
        has_password=bool(user.password_hash),
        google_connected=bool(user.google_sub),
        role=user.role,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        profile=UserProfileBrief(
            full_name=profile.full_name if profile else user.email.split("@")[0],
            avatar_url=profile.avatar_url if profile else None,
            job_title=profile.job_title if profile else None,
            timezone=profile.timezone if profile else "UTC",
            bio=profile.bio if profile else None,
        ),
        preferences=UserPreferencesBrief(
            theme=(prefs.theme if prefs else "system"),  # type: ignore[arg-type]
            email_notifications=prefs.email_notifications if prefs else True,
            deadline_reminders=prefs.deadline_reminders if prefs else True,
            status_change_notifications=prefs.status_change_notifications if prefs else True,
            completion_notifications=prefs.completion_notifications if prefs else True,
            reminder_hours_before=prefs.reminder_hours_before if prefs else 24,
            week_starts_on=(prefs.week_starts_on if prefs else "monday"),  # type: ignore[arg-type]
            compact_mode=prefs.compact_mode if prefs else False,
            task_reminders=prefs.task_reminders if prefs else True,
            habit_reminders=prefs.habit_reminders if prefs else True,
            goal_deadline_alerts=prefs.goal_deadline_alerts if prefs else True,
            project_milestone_alerts=prefs.project_milestone_alerts if prefs else True,
            focus_completion_notifications=prefs.focus_completion_notifications if prefs else True,
            daily_focus_target_minutes=prefs.daily_focus_target_minutes if prefs else 120,
        ),
    )


def verify_google_id_token_real(raw_id_token: str, settings: Settings) -> dict:
    """Cryptographically verify a Google Identity Services ID token."""
    if not settings.google_oauth_configured:
        raise ServiceUnavailableError(
            "Google OAuth is not configured on this server. Set GOOGLE_CLIENT_ID to enable it.",
            code="google_oauth_unconfigured",
        )
    try:
        claims = google_id_token.verify_oauth2_token(
            raw_id_token,
            google_requests.Request(),
            audience=settings.google_client_id,
        )
    except Exception as exc:
        logger.warning("Google ID token verification failed", extra={"extra_data": {"error": str(exc)}})
        raise UnauthorizedError("Invalid or expired Google sign-in token.", code="invalid_google_token") from exc

    issuer = claims.get("iss")
    if issuer not in ("accounts.google.com", "https://accounts.google.com"):
        raise UnauthorizedError("Invalid Google token issuer.", code="invalid_google_token")
    if not claims.get("email_verified"):
        raise UnauthorizedError("Your Google account email is not verified.", code="google_email_unverified")
    if not claims.get("sub") or not claims.get("email"):
        raise UnauthorizedError("Incomplete identity claims from Google.", code="invalid_google_token")
    return claims


class AuthService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo = UserRepository(db)
        self.engagement = EngagementService(db)
        self.email_service = EmailService(self.settings)

    def seed_default_categories(self, user_id: uuid.UUID) -> None:
        for order, (name, slug, color, description) in enumerate(DEFAULT_CATEGORIES):
            self.db.add(
                TrackerCategory(
                    user_id=user_id,
                    name=name,
                    slug=slug,
                    color=color,
                    description=description,
                    sort_order=order,
                    is_default=True,
                )
            )

    def _create_session_and_tokens(
        self,
        user: User,
        *,
        remember_me: bool,
        ip_address: str | None,
        user_agent: str | None,
    ) -> IssuedTokens:
        raw_refresh = generate_opaque_token(48)
        days = (
            self.settings.refresh_token_remember_days
            if remember_me
            else self.settings.refresh_token_expire_days
        )
        now = _utcnow()
        expires_at = now + timedelta(days=days)
        session = UserSession(
            user_id=user.id,
            family_id=uuid.uuid4(),
            refresh_token_hash=hash_token(raw_refresh),
            ip_address=ip_address[:64] if ip_address else None,
            user_agent=user_agent[:512] if user_agent else None,
            remember_me=remember_me,
            last_active_at=now,
            expires_at=expires_at,
        )
        self.repo.create_session(session)
        access_token, _ = create_access_token(
            user_id=user.id, session_id=session.id, settings=self.settings
        )
        return IssuedTokens(
            access_token=access_token,
            refresh_token=raw_refresh,
            csrf_token=generate_csrf_token(),
            session_id=session.id,
            refresh_max_age=days * 86400,
            access_max_age=self.settings.access_token_expire_minutes * 60,
        )

    def _create_verification_token(self, user: User) -> str:
        self.repo.invalidate_open_verification_tokens(user.id)
        raw_token = generate_opaque_token(32)
        record = EmailVerificationToken(
            user_id=user.id,
            email=user.email,
            token_hash=hash_token(raw_token),
            expires_at=_utcnow() + timedelta(hours=self.settings.email_verification_expire_hours),
        )
        self.db.add(record)
        self.db.flush()
        return raw_token

    def register(
        self,
        payload: RegisterRequest,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[User, IssuedTokens, bool]:
        if payload.password != payload.confirm_password:
            raise BadRequestError(
                "Passwords do not match.",
                code="password_mismatch",
                details=[{"field": "confirm_password", "issue": "Passwords do not match."}],
            )

        existing = self.repo.get_by_email(payload.email, include_deleted=True)
        if existing is not None:
            raise ConflictError(
                "An account with this email address already exists.",
                code="email_exists",
            )

        now = _utcnow()
        user = User(
            email=payload.email,
            password_hash=hash_password(payload.password, self.settings),
            auth_provider="email",
            role="user",
            is_active=True,
            last_login_at=now,
        )
        user.profile = UserProfile(full_name=payload.full_name, timezone="UTC")
        user.preferences = UserPreference()
        self.db.add(user)
        self.db.flush()

        self.seed_default_categories(user.id)
        verify_token = self._create_verification_token(user)
        tokens = self._create_session_and_tokens(
            user, remember_me=False, ip_address=ip_address, user_agent=user_agent
        )
        self.engagement.log_activity(
            user_id=user.id,
            action="auth.registered",
            entity_type="user",
            entity_id=user.id,
            summary="Account created with email and password.",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.engagement.create_notification(
            user=user,
            type="system",
            title="Welcome to Cadence",
            message="Verify your email address to enable deadline reminders and full account recovery.",
        )
        self.db.commit()
        self.db.refresh(user)

        sent = self.email_service.send_verification_email(
            to=user.email,
            full_name=payload.full_name,
            token=verify_token,
        )
        return user, tokens, sent

    def login(
        self,
        payload: LoginRequest,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[User, IssuedTokens]:
        user = self.repo.get_by_email(payload.email)
        now = _utcnow()

        if user is None or not user.is_active:
            verify_dummy_password(payload.password, self.settings)
            raise UnauthorizedError("Invalid email or password.", code="invalid_credentials")

        if user.locked_until and user.locked_until > now:
            retry_after = max(1, int((user.locked_until - now).total_seconds()))
            raise AccountLockedError(
                "Account temporarily locked due to repeated failed sign-in attempts. Try again later.",
                retry_after=retry_after,
            )

        if not user.password_hash:
            verify_dummy_password(payload.password, self.settings)
            raise UnauthorizedError(
                "Invalid email or password. If you signed up with Google, continue with Google.",
                code="invalid_credentials",
            )

        if not verify_password(payload.password, user.password_hash, self.settings):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= self.settings.max_failed_login_attempts:
                user.locked_until = now + timedelta(minutes=self.settings.lockout_minutes)
                self.engagement.log_activity(
                    user_id=user.id,
                    action="auth.account_locked",
                    entity_type="user",
                    entity_id=user.id,
                    summary="Account temporarily locked after repeated failed sign-in attempts.",
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
            self.db.commit()
            raise UnauthorizedError("Invalid email or password.", code="invalid_credentials")

        # Upgrade hash parameters transparently if policy tightened
        if needs_rehash(user.password_hash, self.settings):
            user.password_hash = hash_password(payload.password, self.settings)

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        tokens = self._create_session_and_tokens(
            user, remember_me=payload.remember_me, ip_address=ip_address, user_agent=user_agent
        )
        self.engagement.log_activity(
            user_id=user.id,
            action="auth.login",
            entity_type="user",
            entity_id=user.id,
            summary="Signed in with email and password.",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.commit()
        self.db.refresh(user)
        return user, tokens

    def authenticate_google(
        self,
        raw_id_token: str,
        *,
        remember_me: bool,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[User, IssuedTokens]:
        claims = verify_google_id_token_real(raw_id_token, self.settings)
        google_sub = str(claims["sub"])
        email = str(claims["email"]).strip().lower()
        full_name = str(claims.get("name") or email.split("@")[0]).strip()[:120]
        picture = claims.get("picture")
        now = _utcnow()

        user = self.repo.get_by_google_sub(google_sub)
        if user is None:
            existing_by_email = self.repo.get_by_email(email, include_deleted=True)
            if existing_by_email is not None:
                if existing_by_email.deleted_at is not None or not existing_by_email.is_active:
                    raise UnauthorizedError("This account is disabled.", code="account_disabled")
                if existing_by_email.google_sub and existing_by_email.google_sub != google_sub:
                    raise ConflictError(
                        "This email is already linked to another Google account.",
                        code="google_sub_mismatch",
                    )
                existing_by_email.google_sub = google_sub
                existing_by_email.auth_provider = "both" if existing_by_email.password_hash else "google"
                if existing_by_email.email_verified_at is None:
                    existing_by_email.email_verified_at = now
                if existing_by_email.profile and not existing_by_email.profile.avatar_url and picture:
                    existing_by_email.profile.avatar_url = str(picture)[:512]
                user = existing_by_email
                action = "auth.google_linked"
                summary = "Linked Google account and signed in."
            else:
                user = User(
                    email=email,
                    email_verified_at=now,
                    password_hash=None,
                    google_sub=google_sub,
                    auth_provider="google",
                    role="user",
                    is_active=True,
                    last_login_at=now,
                )
                user.profile = UserProfile(
                    full_name=full_name,
                    avatar_url=str(picture)[:512] if picture else None,
                    timezone="UTC",
                )
                user.preferences = UserPreference()
                self.db.add(user)
                self.db.flush()
                self.seed_default_categories(user.id)
                action = "auth.registered_google"
                summary = "Account created with Google OAuth."
        else:
            if not user.is_active:
                raise UnauthorizedError("This account is disabled.", code="account_disabled")
            action = "auth.login_google"
            summary = "Signed in with Google OAuth."

        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = now
        tokens = self._create_session_and_tokens(
            user, remember_me=remember_me, ip_address=ip_address, user_agent=user_agent
        )
        self.engagement.log_activity(
            user_id=user.id,
            action=action,
            entity_type="user",
            entity_id=user.id,
            summary=summary,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.commit()
        self.db.refresh(user)
        return user, tokens

    def refresh_session(
        self,
        raw_refresh_token: str | None,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[User, IssuedTokens]:
        if not raw_refresh_token:
            raise UnauthorizedError("Refresh token missing.", code="missing_refresh_token")

        token_hash = hash_token(raw_refresh_token)
        now = _utcnow()
        session = self.repo.get_session_by_refresh_hash(token_hash)

        if session is None:
            # Check reuse of an already-rotated token -> revoke entire session family!
            reused = self.repo.get_session_by_previous_refresh_hash(token_hash)
            if reused is not None:
                self.repo.revoke_session_family(reused.family_id, reason="refresh_token_reuse")
                self.engagement.log_activity(
                    user_id=reused.user_id,
                    action="auth.refresh_reuse_detected",
                    entity_type="session",
                    entity_id=reused.id,
                    summary="Suspicious refresh token reuse detected; session family revoked.",
                    ip_address=ip_address,
                    user_agent=user_agent,
                )
                self.db.commit()
            raise UnauthorizedError("Invalid refresh session.", code="invalid_refresh_token")

        if session.revoked_at is not None or session.expires_at <= now:
            raise UnauthorizedError("Session has expired. Please sign in again.", code="session_expired")

        user = self.repo.get_by_id(session.user_id)
        if user is None:
            raise UnauthorizedError("Account is unavailable.", code="account_unavailable")

        # Rotate refresh token atomically
        new_raw_refresh = generate_opaque_token(48)
        days = (
            self.settings.refresh_token_remember_days
            if session.remember_me
            else self.settings.refresh_token_expire_days
        )
        session.previous_token_hash = session.refresh_token_hash
        session.refresh_token_hash = hash_token(new_raw_refresh)
        session.last_active_at = now
        session.expires_at = now + timedelta(days=days)
        if ip_address:
            session.ip_address = ip_address[:64]
        if user_agent:
            session.user_agent = user_agent[:512]

        access_token, _ = create_access_token(
            user_id=user.id, session_id=session.id, settings=self.settings
        )
        self.db.commit()
        return user, IssuedTokens(
            access_token=access_token,
            refresh_token=new_raw_refresh,
            csrf_token=generate_csrf_token(),
            session_id=session.id,
            refresh_max_age=days * 86400,
            access_max_age=self.settings.access_token_expire_minutes * 60,
        )

    def logout(self, raw_refresh_token: str | None, *, session_id: uuid.UUID | None = None, user_id: uuid.UUID | None = None) -> None:
        now = _utcnow()
        session = None
        if raw_refresh_token:
            session = self.repo.get_session_by_refresh_hash(hash_token(raw_refresh_token))
        if session is None and session_id and user_id:
            session = self.repo.get_session_by_id(session_id, user_id)
        if session is not None and session.revoked_at is None:
            session.revoked_at = now
            session.revoke_reason = "user_logout"
            self.engagement.log_activity(
                user_id=session.user_id,
                action="auth.logout",
                entity_type="session",
                entity_id=session.id,
                summary="Signed out of session.",
            )
            self.db.commit()

    def forgot_password(self, payload: ForgotPasswordRequest, *, ip_address: str | None) -> None:
        """Issue a reset token when user exists; caller always receives generic 200."""
        user = self.repo.get_by_email(payload.email)
        if user is None or not user.is_active:
            return

        self.repo.invalidate_open_reset_tokens(user.id)
        raw_token = generate_opaque_token(32)
        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=_utcnow() + timedelta(minutes=self.settings.password_reset_expire_minutes),
            requested_ip=ip_address[:64] if ip_address else None,
        )
        self.db.add(reset_record)
        self.engagement.log_activity(
            user_id=user.id,
            action="auth.password_reset_requested",
            entity_type="user",
            entity_id=user.id,
            summary="Password reset link requested.",
            ip_address=ip_address,
        )
        self.db.commit()

        full_name = user.profile.full_name if user.profile else user.email
        self.email_service.send_password_reset_email(
            to=user.email, full_name=full_name, token=raw_token
        )

    def reset_password(self, payload: ResetPasswordRequest, *, ip_address: str | None, user_agent: str | None) -> None:
        if payload.new_password != payload.confirm_password:
            raise BadRequestError(
                "Passwords do not match.",
                code="password_mismatch",
                details=[{"field": "confirm_password", "issue": "Passwords do not match."}],
            )
        token_record = self.repo.get_password_reset_token(hash_token(payload.token))
        now = _utcnow()
        if token_record is None or token_record.used_at is not None or token_record.expires_at <= now:
            raise BadRequestError("This password reset link is invalid or has expired.", code="invalid_reset_token")

        user = self.repo.get_by_id(token_record.user_id)
        if user is None:
            raise BadRequestError("This password reset link is invalid or has expired.", code="invalid_reset_token")

        user.password_hash = hash_password(payload.new_password, self.settings)
        user.auth_provider = "both" if user.google_sub else "email"
        user.failed_login_attempts = 0
        user.locked_until = None
        token_record.used_at = now
        self.repo.invalidate_open_reset_tokens(user.id)
        self.repo.revoke_all_user_sessions(user.id, reason="password_reset")
        self.engagement.log_activity(
            user_id=user.id,
            action="auth.password_reset_completed",
            entity_type="user",
            entity_id=user.id,
            summary="Password reset completed; all prior sessions revoked.",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.engagement.create_notification(
            user=user,
            type="security",
            title="Password changed",
            message="Your account password was reset and all previous sessions were signed out.",
        )
        self.db.commit()

    def verify_email(self, raw_token: str) -> None:
        record = self.repo.get_email_verification_token(hash_token(raw_token))
        now = _utcnow()
        if record is None or record.used_at is not None or record.expires_at <= now:
            raise BadRequestError("This verification link is invalid or has expired.", code="invalid_verification_token")

        user = self.repo.get_by_id(record.user_id)
        if user is None:
            raise BadRequestError("This verification link is invalid or has expired.", code="invalid_verification_token")

        record.used_at = now
        if record.email != user.email:
            # Handle verified pending email change safely if not taken
            conflict = self.repo.get_by_email(record.email, include_deleted=True)
            if conflict is not None and conflict.id != user.id:
                raise ConflictError("That email address is already registered to another account.")
            user.email = record.email
        user.email_verified_at = now
        self.engagement.log_activity(
            user_id=user.id,
            action="auth.email_verified",
            entity_type="user",
            entity_id=user.id,
            summary="Email address verified.",
        )
        self.db.commit()

    def resend_verification(self, *, user: User | None = None, email: str | None = None) -> bool:
        target = user
        if target is None and email:
            target = self.repo.get_by_email(email)
        if target is None or not target.is_active or target.email_verified_at is not None:
            return False

        raw_token = self._create_verification_token(target)
        self.db.commit()
        full_name = target.profile.full_name if target.profile else target.email
        return self.email_service.send_verification_email(
            to=target.email, full_name=full_name, token=raw_token
        )
