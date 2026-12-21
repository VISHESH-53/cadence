"""User profile, preferences, avatar upload, sessions, and account deletion service."""

from __future__ import annotations

import io
import uuid
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import available_timezones

from PIL import Image, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.email import EmailService
from app.core.exceptions import BadRequestError, ConflictError, NotFoundError, UnauthorizedError
from app.core.redis_client import get_cache
from app.core.security import generate_opaque_token, hash_password, hash_token, verify_password
from app.core.storage import ObjectStorageService
from app.models.user import EmailVerificationToken, User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import AuthUserResponse, UserPreferencesBrief
from app.schemas.user import (
    DeleteAccountRequest,
    SessionItemResponse,
    UpdateMeRequest,
    UpdatePasswordRequest,
    UpdatePreferencesRequest,
)
from app.services.auth_service import serialize_auth_user
from app.services.engagement_service import EngagementService

ALLOWED_IMAGE_FORMATS = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}
_VALID_TIMEZONES = available_timezones() | {"UTC"}


def _utcnow() -> datetime:
    return datetime.now(UTC)


class UserService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.repo = UserRepository(db)
        self.engagement = EngagementService(db)
        self.email_service = EmailService(self.settings)

    def _avatar_dir(self) -> Path:
        path = Path(self.settings.upload_dir).resolve() / "avatars"
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _delete_local_avatar_file(self, avatar_url: str | None) -> None:
        prefix = f"{self.settings.api_v1_prefix}/users/avatars/"
        if not avatar_url or not avatar_url.startswith(prefix):
            return
        filename = Path(avatar_url[len(prefix):]).name
        if not filename or "/" in filename or "\\" in filename or ".." in filename:
            return
        target = (self._avatar_dir() / filename).resolve()
        if target.parent == self._avatar_dir().resolve() and target.exists():
            target.unlink(missing_ok=True)

    def get_me(self, user: User) -> AuthUserResponse:
        return serialize_auth_user(user)

    def update_me(
        self,
        user: User,
        payload: UpdateMeRequest,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[AuthUserResponse, bool]:
        profile = user.profile
        email_verification_sent = False
        changes: list[str] = []

        if payload.full_name is not None:
            profile.full_name = payload.full_name
            changes.append("name")
        if payload.job_title is not None:
            profile.job_title = payload.job_title.strip() or None
            changes.append("job title")
        if payload.bio is not None:
            profile.bio = payload.bio.strip() or None
            changes.append("bio")
        if payload.timezone is not None:
            if payload.timezone not in _VALID_TIMEZONES:
                raise BadRequestError("Invalid IANA timezone identifier.", code="invalid_timezone")
            profile.timezone = payload.timezone
            changes.append("timezone")

        verify_token: str | None = None
        new_email: str | None = None
        if payload.email is not None and payload.email != user.email:
            conflict = self.repo.get_by_email(payload.email, include_deleted=True)
            if conflict is not None and conflict.id != user.id:
                raise ConflictError("That email address is already in use.", code="email_exists")
            user.email = payload.email
            user.email_verified_at = None
            new_email = payload.email
            self.repo.invalidate_open_verification_tokens(user.id)
            verify_token = generate_opaque_token(32)
            self.db.add(
                EmailVerificationToken(
                    user_id=user.id,
                    email=payload.email,
                    token_hash=hash_token(verify_token),
                    expires_at=_utcnow()
                    + timedelta_hours(self.settings.email_verification_expire_hours),
                )
            )
            changes.append("email")

        if changes:
            self.engagement.log_activity(
                user_id=user.id,
                action="user.profile_updated",
                entity_type="user",
                entity_id=user.id,
                summary=f"Updated profile ({', '.join(changes)}).",
                ip_address=ip_address,
                user_agent=user_agent,
            )
        self.db.commit()
        self.db.refresh(user)

        if verify_token and new_email:
            email_verification_sent = self.email_service.send_verification_email(
                to=new_email, full_name=profile.full_name, token=verify_token
            )

        return serialize_auth_user(user), email_verification_sent

    def update_password(
        self,
        user: User,
        payload: UpdatePasswordRequest,
        *,
        current_session_id: uuid.UUID,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        if payload.new_password != payload.confirm_password:
            raise BadRequestError(
                "Passwords do not match.",
                code="password_mismatch",
                details=[{"field": "confirm_password", "issue": "Passwords do not match."}],
            )

        if user.password_hash:
            if not payload.current_password or not verify_password(
                payload.current_password, user.password_hash, self.settings
            ):
                raise UnauthorizedError("Current password is incorrect.", code="invalid_current_password")
            if verify_password(payload.new_password, user.password_hash, self.settings):
                raise BadRequestError("New password must be different from your current password.", code="same_password")

        user.password_hash = hash_password(payload.new_password, self.settings)
        user.auth_provider = "both" if user.google_sub else "email"
        self.repo.revoke_all_user_sessions(
            user.id, reason="password_changed", exclude_session_id=current_session_id
        )
        self.engagement.log_activity(
            user_id=user.id,
            action="user.password_changed",
            entity_type="user",
            entity_id=user.id,
            summary="Account password updated; other sessions signed out.",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.engagement.create_notification(
            user=user,
            type="security",
            title="Password updated",
            message="Your password was changed and other active sessions were revoked.",
        )
        self.db.commit()

    def upload_avatar(self, user: User, *, content: bytes, content_type: str | None) -> AuthUserResponse:
        if len(content) == 0:
            raise BadRequestError("Uploaded file is empty.", code="empty_file")
        if len(content) > self.settings.max_avatar_bytes:
            raise BadRequestError("Avatar must be 2 MB or smaller.", code="file_too_large")
        if content_type and content_type.lower() not in ("image/png", "image/jpeg", "image/webp"):
            raise BadRequestError("Only PNG, JPEG, and WebP images are supported.", code="unsupported_media_type")

        try:
            with Image.open(io.BytesIO(content)) as img:
                fmt = (img.format or "").upper()
                if fmt not in ALLOWED_IMAGE_FORMATS:
                    raise BadRequestError("Only valid PNG, JPEG, and WebP images are allowed.", code="invalid_image")
                img.verify()
            # Re-open and re-encode to strip EXIF metadata and guarantee valid image payload
            with Image.open(io.BytesIO(content)) as img:
                img = img.convert("RGB")
                img.thumbnail((512, 512))
                filename = f"{uuid.uuid4().hex}.webp"
                buf = io.BytesIO()
                img.save(buf, format="WEBP", quality=85, method=4)
                webp_bytes = buf.getvalue()
        except BadRequestError:
            raise
        except (UnidentifiedImageError, OSError) as exc:
            raise BadRequestError("File is not a valid image.", code="invalid_image") from exc

        storage = ObjectStorageService(self.settings)
        old_url = user.profile.avatar_url
        uploaded_url = storage.put_bytes(f"avatars/{filename}", webp_bytes, "image/webp")
        if uploaded_url:
            storage.delete_public_url(old_url)
            self._delete_local_avatar_file(old_url)
            user.profile.avatar_url = uploaded_url
        else:
            dest = self._avatar_dir() / filename
            dest.write_bytes(webp_bytes)
            self._delete_local_avatar_file(old_url)
            user.profile.avatar_url = f"{self.settings.api_v1_prefix}/users/avatars/{filename}"
        self.engagement.log_activity(
            user_id=user.id,
            action="user.avatar_updated",
            entity_type="user",
            entity_id=user.id,
            summary="Updated profile picture.",
        )
        self.db.commit()
        self.db.refresh(user)
        return serialize_auth_user(user)

    def remove_avatar(self, user: User) -> AuthUserResponse:
        ObjectStorageService(self.settings).delete_public_url(user.profile.avatar_url)
        self._delete_local_avatar_file(user.profile.avatar_url)
        user.profile.avatar_url = None
        self.db.commit()
        self.db.refresh(user)
        return serialize_auth_user(user)

    def get_preferences(self, user: User) -> UserPreferencesBrief:
        prefs = user.preferences
        return UserPreferencesBrief(
            theme=prefs.theme,  # type: ignore[arg-type]
            email_notifications=prefs.email_notifications,
            deadline_reminders=prefs.deadline_reminders,
            status_change_notifications=prefs.status_change_notifications,
            completion_notifications=prefs.completion_notifications,
            reminder_hours_before=prefs.reminder_hours_before,
            week_starts_on=prefs.week_starts_on,  # type: ignore[arg-type]
            compact_mode=prefs.compact_mode,
            task_reminders=prefs.task_reminders,
            habit_reminders=prefs.habit_reminders,
            goal_deadline_alerts=prefs.goal_deadline_alerts,
            project_milestone_alerts=prefs.project_milestone_alerts,
            focus_completion_notifications=prefs.focus_completion_notifications,
            daily_focus_target_minutes=prefs.daily_focus_target_minutes,
        )

    def update_preferences(self, user: User, payload: UpdatePreferencesRequest) -> UserPreferencesBrief:
        prefs = user.preferences
        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            if value is not None:
                setattr(prefs, field, value)
        self.db.commit()
        self.db.refresh(prefs)
        return self.get_preferences(user)

    def list_sessions(self, user: User, *, current_session_id: uuid.UUID) -> list[SessionItemResponse]:
        sessions = self.repo.list_active_sessions(user.id)
        return [
            SessionItemResponse(
                id=s.id,
                ip_address=s.ip_address,
                user_agent=s.user_agent,
                remember_me=s.remember_me,
                is_current=(s.id == current_session_id),
                last_active_at=s.last_active_at,
                expires_at=s.expires_at,
                created_at=s.created_at,
            )
            for s in sessions
        ]

    def revoke_session(self, user: User, session_id: uuid.UUID) -> None:
        session = self.repo.get_session_by_id(session_id, user.id)
        if session is None:
            raise NotFoundError("Session not found.")
        if session.revoked_at is None:
            session.revoked_at = _utcnow()
            session.revoke_reason = "user_revoked"
            self.engagement.log_activity(
                user_id=user.id,
                action="auth.session_revoked",
                entity_type="session",
                entity_id=session.id,
                summary="Revoked an active session.",
            )
            self.db.commit()

    def revoke_other_sessions(self, user: User, *, current_session_id: uuid.UUID) -> int:
        count = self.repo.revoke_all_user_sessions(
            user.id, reason="user_revoked_others", exclude_session_id=current_session_id
        )
        if count:
            self.engagement.log_activity(
                user_id=user.id,
                action="auth.other_sessions_revoked",
                entity_type="user",
                entity_id=user.id,
                summary=f"Signed out of {count} other session(s).",
            )
        self.db.commit()
        return count

    def disconnect_google(self, user: User) -> AuthUserResponse:
        if not user.google_sub:
            raise BadRequestError("Google account is not connected.", code="google_not_connected")
        if not user.password_hash:
            raise BadRequestError(
                "Set a password before disconnecting Google so you do not lose access to your account.",
                code="password_required_before_unlink",
            )
        user.google_sub = None
        user.auth_provider = "email"
        self.engagement.log_activity(
            user_id=user.id,
            action="auth.google_disconnected",
            entity_type="user",
            entity_id=user.id,
            summary="Disconnected Google OAuth account.",
        )
        self.db.commit()
        self.db.refresh(user)
        return serialize_auth_user(user)

    def delete_account(self, user: User, payload: DeleteAccountRequest) -> None:
        if payload.confirmation.strip() != "DELETE":
            raise BadRequestError("Type DELETE to confirm permanent account deletion.", code="invalid_confirmation")
        if user.password_hash:
            if not payload.password or not verify_password(
                payload.password, user.password_hash, self.settings
            ):
                raise UnauthorizedError("Incorrect password.", code="invalid_credentials")

        avatar_url = user.profile.avatar_url if user.profile else None
        user_id = user.id
        self.db.delete(user)
        self.db.commit()
        self._delete_local_avatar_file(avatar_url)
        get_cache().delete_prefix(f"cadence:analytics:{user_id}:")


def timedelta_hours(hours: int):
    from datetime import timedelta

    return timedelta(hours=hours)
