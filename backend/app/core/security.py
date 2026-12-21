"""Cryptographic primitives: Argon2id, JWT, opaque tokens, and CSRF."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import Settings, get_settings

_HASHER_CACHE: dict[tuple[int, int, int], PasswordHasher] = {}
_DUMMY_HASH_CACHE: dict[tuple[int, int, int], str] = {}

COMMON_WEAK_PASSWORDS = frozenset(
    {
        "password",
        "password123",
        "12345678",
        "123456789",
        "qwerty123",
        "letmein123",
        "welcome123",
        "admin1234",
        "iloveyou1",
        "abc123456",
    }
)


def _get_hasher(settings: Settings | None = None) -> PasswordHasher:
    cfg = settings or get_settings()
    key = (cfg.argon2_time_cost, cfg.argon2_memory_cost, cfg.argon2_parallelism)
    if key not in _HASHER_CACHE:
        _HASHER_CACHE[key] = PasswordHasher(
            time_cost=cfg.argon2_time_cost,
            memory_cost=cfg.argon2_memory_cost,
            parallelism=cfg.argon2_parallelism,
            hash_len=32,
            salt_len=16,
        )
    return _HASHER_CACHE[key]


def hash_password(password: str, settings: Settings | None = None) -> str:
    """Hash a plaintext password using Argon2id."""
    return _get_hasher(settings).hash(password)


def verify_password(password: str, password_hash: str, settings: Settings | None = None) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _get_hasher(settings).verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def verify_dummy_password(password: str, settings: Settings | None = None) -> None:
    """Perform constant-cost Argon2id work when a user email is absent."""
    cfg = settings or get_settings()
    key = (cfg.argon2_time_cost, cfg.argon2_memory_cost, cfg.argon2_parallelism)
    if key not in _DUMMY_HASH_CACHE:
        _DUMMY_HASH_CACHE[key] = _get_hasher(cfg).hash("cadence-dummy-timing-guard-v1")
    verify_password(password, _DUMMY_HASH_CACHE[key], cfg)


def needs_rehash(password_hash: str, settings: Settings | None = None) -> bool:
    """Return True if stored Argon2id parameters should be upgraded."""
    try:
        return _get_hasher(settings).check_needs_rehash(password_hash)
    except Exception:
        return False


def validate_password_strength(password: str) -> list[str]:
    """Validate SaaS password policy and return clear violation messages."""
    issues: list[str] = []
    if len(password) < 10:
        issues.append("Password must be at least 10 characters long.")
    if len(password) > 128:
        issues.append("Password must not exceed 128 characters.")
    if not re.search(r"[a-z]", password):
        issues.append("Password must include at least one lowercase letter.")
    if not re.search(r"[A-Z]", password):
        issues.append("Password must include at least one uppercase letter.")
    if not re.search(r"\d", password):
        issues.append("Password must include at least one number.")
    if not re.search(r"[^A-Za-z0-9]", password):
        issues.append("Password must include at least one special character.")
    if password.lower() in COMMON_WEAK_PASSWORDS:
        issues.append("Password is too common. Please choose a stronger password.")
    return issues


def generate_opaque_token(nbytes: int = 48) -> str:
    """Generate a cryptographically strong URL-safe opaque token."""
    return secrets.token_urlsafe(nbytes)


def generate_csrf_token() -> str:
    """Generate a CSRF double-submit token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """SHA-256 hex digest for storing high-entropy tokens safely in DB."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def constant_time_equals(a: str | None, b: str | None) -> bool:
    """Compare two secrets without leaking timing information."""
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def create_access_token(
    *,
    user_id: UUID,
    session_id: UUID,
    settings: Settings | None = None,
) -> tuple[str, datetime]:
    """Mint a short-lived signed JWT access token bound to a session ID."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=cfg.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "sid": str(session_id),
        "jti": secrets.token_hex(16),
        "type": "access",
        "iss": cfg.jwt_issuer,
        "aud": cfg.jwt_audience,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(payload, cfg.secret_key, algorithm="HS256")
    return encoded, expires_at


def decode_access_token(token: str, settings: Settings | None = None) -> dict[str, Any]:
    """Decode and strictly verify an access JWT."""
    cfg = settings or get_settings()
    payload = jwt.decode(
        token,
        cfg.secret_key,
        algorithms=["HS256"],
        audience=cfg.jwt_audience,
        issuer=cfg.jwt_issuer,
        options={"require": ["sub", "sid", "exp", "iat", "iss", "aud", "type"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload
