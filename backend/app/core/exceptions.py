"""Structured application exceptions and HTTP status mapping."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base domain exception serialized safely to JSON."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        code: str = "bad_request",
        details: list[dict[str, Any]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or []
        self.headers = headers or {}


class BadRequestError(AppError):
    def __init__(self, message: str = "Invalid request.", code: str = "bad_request", details: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message, status_code=400, code=code, details=details)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required.", code: str = "unauthorized") -> None:
        super().__init__(message, status_code=401, code=code)


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this action.", code: str = "forbidden") -> None:
        super().__init__(message, status_code=403, code=code)


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found.", code: str = "not_found") -> None:
        super().__init__(message, status_code=404, code=code)


class ConflictError(AppError):
    def __init__(self, message: str = "Resource already exists.", code: str = "conflict") -> None:
        super().__init__(message, status_code=409, code=code)


class AccountLockedError(AppError):
    def __init__(self, message: str = "Account temporarily locked due to repeated failed attempts.", retry_after: int = 900) -> None:
        super().__init__(
            message,
            status_code=423,
            code="account_locked",
            headers={"Retry-After": str(retry_after)},
        )


class RateLimitError(AppError):
    def __init__(self, message: str = "Too many requests. Please try again later.", retry_after: int = 60) -> None:
        super().__init__(
            message,
            status_code=429,
            code="rate_limit_exceeded",
            headers={"Retry-After": str(retry_after)},
        )


class ServiceUnavailableError(AppError):
    def __init__(self, message: str = "External service is not configured or unavailable.", code: str = "service_unavailable") -> None:
        super().__init__(message, status_code=503, code=code)
