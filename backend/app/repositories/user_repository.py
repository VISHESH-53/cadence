"""Data access layer for users, profiles, preferences, sessions, and auth tokens."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.models.user import (
    EmailVerificationToken,
    PasswordResetToken,
    User,
    UserSession,
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: UUID, *, include_deleted: bool = False) -> User | None:
        stmt = (
            select(User)
            .options(joinedload(User.profile), joinedload(User.preferences))
            .where(User.id == user_id)
        )
        if not include_deleted:
            stmt = stmt.where(User.deleted_at.is_(None), User.is_active.is_(True))
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def get_by_email(self, email: str, *, include_deleted: bool = False) -> User | None:
        normalized = email.strip().lower()
        stmt = (
            select(User)
            .options(joinedload(User.profile), joinedload(User.preferences))
            .where(User.email == normalized)
        )
        if not include_deleted:
            stmt = stmt.where(User.deleted_at.is_(None))
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def get_by_google_sub(self, google_sub: str) -> User | None:
        stmt = (
            select(User)
            .options(joinedload(User.profile), joinedload(User.preferences))
            .where(User.google_sub == google_sub, User.deleted_at.is_(None))
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def create_session(self, session: UserSession) -> UserSession:
        self.db.add(session)
        self.db.flush()
        return session

    def get_session_by_id(self, session_id: UUID, user_id: UUID) -> UserSession | None:
        stmt = select(UserSession).where(
            UserSession.id == session_id,
            UserSession.user_id == user_id,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_session_by_refresh_hash(self, token_hash: str) -> UserSession | None:
        stmt = select(UserSession).where(UserSession.refresh_token_hash == token_hash)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_session_by_previous_refresh_hash(self, token_hash: str) -> UserSession | None:
        stmt = select(UserSession).where(UserSession.previous_token_hash == token_hash)
        return self.db.execute(stmt).scalar_one_or_none()

    def list_active_sessions(self, user_id: UUID) -> list[UserSession]:
        now = _utcnow()
        stmt = (
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
            .order_by(UserSession.last_active_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def revoke_session_family(self, family_id: UUID, reason: str) -> int:
        now = _utcnow()
        stmt = (
            update(UserSession)
            .where(UserSession.family_id == family_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now, revoke_reason=reason)
        )
        result = self.db.execute(stmt)
        return int(result.rowcount or 0)

    def revoke_all_user_sessions(
        self, user_id: UUID, *, reason: str, exclude_session_id: UUID | None = None
    ) -> int:
        now = _utcnow()
        stmt = update(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
        if exclude_session_id is not None:
            stmt = stmt.where(UserSession.id != exclude_session_id)
        stmt = stmt.values(revoked_at=now, revoke_reason=reason)
        result = self.db.execute(stmt)
        return int(result.rowcount or 0)

    def get_password_reset_token(self, token_hash: str) -> PasswordResetToken | None:
        stmt = select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        return self.db.execute(stmt).scalar_one_or_none()

    def invalidate_open_reset_tokens(self, user_id: UUID) -> None:
        now = _utcnow()
        stmt = (
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
        self.db.execute(stmt)

    def get_email_verification_token(self, token_hash: str) -> EmailVerificationToken | None:
        stmt = select(EmailVerificationToken).where(EmailVerificationToken.token_hash == token_hash)
        return self.db.execute(stmt).scalar_one_or_none()

    def invalidate_open_verification_tokens(self, user_id: UUID) -> None:
        now = _utcnow()
        stmt = (
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        self.db.execute(stmt)
