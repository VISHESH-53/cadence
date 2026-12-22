"""FastAPI dependencies: DB sessions, auth, CSRF verification, cookies, and rate limits."""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import ip_address
from uuid import UUID

import jwt
from fastapi import Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.rate_limiter import get_rate_limiter
from app.core.security import constant_time_equals, decode_access_token
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.auth_service import IssuedTokens


@dataclass
class AuthContext:
    user: User
    session_id: UUID


def get_client_ip(request: Request) -> str:
    """Extract a validated client IP from proxy headers without trusting arbitrary strings."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        # Prefer the last valid hop appended by the trusted proxy edge; fall back cleanly.
        for candidate in reversed(forwarded.split(",")):
            raw = candidate.strip()
            try:
                return str(ip_address(raw))[:64]
            except ValueError:
                continue
    host = request.client.host if request.client else "unknown"
    try:
        return str(ip_address(host))[:64]
    except ValueError:
        return (host or "unknown")[:64]


def get_user_agent(request: Request) -> str | None:
    ua = request.headers.get("User-Agent")
    return ua[:512] if ua else None


def set_auth_cookies(response: Response, tokens: IssuedTokens, settings: Settings) -> None:
    common = {
        "secure": settings.cookie_secure,
        "samesite": settings.cookie_samesite,
        "domain": settings.cookie_domain,
    }
    response.set_cookie(
        key=settings.access_cookie_name,
        value=tokens.access_token,
        max_age=tokens.access_max_age,
        httponly=True,
        path="/",
        **common,
    )
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=tokens.refresh_token,
        max_age=tokens.refresh_max_age,
        httponly=True,
        path=f"{settings.api_v1_prefix}/auth",
        **common,
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=tokens.csrf_token,
        max_age=tokens.refresh_max_age,
        httponly=False,
        path="/",
        **common,
    )


def set_csrf_cookie(response: Response, csrf_token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=settings.refresh_token_expire_days * 86400,
        httponly=False,
        path="/",
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        domain=settings.cookie_domain,
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    for key, path in (
        (settings.access_cookie_name, "/"),
        (settings.refresh_cookie_name, f"{settings.api_v1_prefix}/auth"),
        (settings.csrf_cookie_name, "/"),
    ):
        response.delete_cookie(
            key=key,
            path=path,
            domain=settings.cookie_domain,
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
        )


def verify_csrf(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """Enforce double-submit CSRF cookie + header and Origin check on unsafe methods."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return

    origin = request.headers.get("Origin")
    if origin:
        normalized_origin = origin.rstrip("/")
        if normalized_origin not in settings.cors_origins:
            raise ForbiddenError("Invalid request origin.", code="invalid_origin")

    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get("X-CSRF-Token")
    if not constant_time_equals(cookie_token, header_token):
        raise ForbiddenError(
            "Missing or invalid CSRF token. Refresh the page and try again.",
            code="csrf_invalid",
        )


def enforce_auth_rate_limit(request: Request, settings: Settings = Depends(get_settings)) -> None:
    if not settings.rate_limit_enabled:
        return
    ip = get_client_ip(request)
    get_rate_limiter().check(
        f"auth:{request.url.path}:{ip}",
        limit=settings.rate_limit_auth_per_minute,
        window_seconds=60,
    )


def enforce_reset_rate_limit(request: Request, settings: Settings = Depends(get_settings)) -> None:
    if not settings.rate_limit_enabled:
        return
    ip = get_client_ip(request)
    get_rate_limiter().check(
        f"reset:{ip}",
        limit=settings.rate_limit_password_reset_per_hour,
        window_seconds=3600,
    )


def get_auth_context(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    token = request.cookies.get(settings.access_cookie_name)
    if not token:
        raise UnauthorizedError("Authentication required.", code="missing_token")

    try:
        payload = decode_access_token(token, settings)
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Session access token expired.", code="token_expired") from exc
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise UnauthorizedError("Invalid authentication token.", code="invalid_token") from exc

    repo = UserRepository(db)
    session = repo.get_session_by_id(session_id, user_id)
    if session is None or session.revoked_at is not None:
        raise UnauthorizedError("Session has been revoked.", code="session_revoked")

    user = repo.get_by_id(user_id)
    if user is None:
        raise UnauthorizedError("Account is unavailable.", code="account_unavailable")

    if settings.rate_limit_enabled:
        get_rate_limiter().check(
            f"api:{user.id}",
            limit=settings.rate_limit_api_per_minute,
            window_seconds=60,
        )

    return AuthContext(user=user, session_id=session_id)


def get_current_user(auth: AuthContext = Depends(get_auth_context)) -> User:
    return auth.user


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User | None:
    token = request.cookies.get(settings.access_cookie_name)
    if not token:
        return None
    try:
        payload = decode_access_token(token, settings)
        user_id = UUID(str(payload["sub"]))
        session_id = UUID(str(payload["sid"]))
    except Exception:
        return None
    repo = UserRepository(db)
    session = repo.get_session_by_id(session_id, user_id)
    if session is None or session.revoked_at is not None:
        return None
    return repo.get_by_id(user_id)
