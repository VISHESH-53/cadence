"""HTTP middleware: request ID correlation, structured access logging, body-size guard, selective gzip, and security headers."""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import Settings
from app.core.logging import request_id_ctx

logger = logging.getLogger("cadence.http")

_DOC_SUFFIXES = ("/docs", "/redoc", "/openapi.json")


class MaxBodySizeMiddleware:
    """Reject oversized HTTP request bodies early (HTTP 413) to protect memory."""

    def __init__(self, app: ASGIApp, max_bytes: int = 6 * 1024 * 1024) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            headers = dict(scope.get("headers") or [])
            raw_len = headers.get(b"content-length")
            if raw_len is not None:
                try:
                    content_length = int(raw_len.decode("ascii"))
                except ValueError:
                    content_length = 0
                if content_length > self.max_bytes:
                    resp = JSONResponse(
                        status_code=413,
                        content={
                            "error": {
                                "code": "payload_too_large",
                                "message": "Request body exceeds the maximum allowed size.",
                                "details": [],
                                "request_id": request_id_ctx.get(),
                            }
                        },
                    )
                    await resp(scope, receive, send)
                    return
        await self.app(scope, receive, send)


class SelectiveGZipMiddleware:
    """Compress JSON/text responses >= minimum_size while bypassing SSE streaming routes."""

    def __init__(self, app: ASGIApp, minimum_size: int = 1024) -> None:
        self._app = app
        self._gzip = GZipMiddleware(app, minimum_size=minimum_size)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            path = scope.get("path", "")
            headers = dict(scope.get("headers") or [])
            accept = headers.get(b"accept", b"").lower()
            if path.endswith("/stream") or b"text/event-stream" in accept:
                await self._app(scope, receive, send)
                return
        await self._gzip(scope, receive, send)


class RequestContextAndSecurityMiddleware(BaseHTTPMiddleware):
    """Attach request IDs, log request summaries, and inject strict security headers."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self._settings = settings

    async def dispatch(self, request: Request, call_next) -> Response:
        incoming_id = request.headers.get("X-Request-ID")
        request_id = (
            incoming_id[:64]
            if incoming_id and incoming_id.replace("-", "").isalnum()
            else f"req_{uuid.uuid4().hex[:20]}"
        )
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            request_id_ctx.reset(token)

        path = request.url.path
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(self), geolocation=()"
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        response.headers["X-XSS-Protection"] = "0"
        if path.startswith(self._settings.api_v1_prefix):
            # Disable intermediary caching of authenticated API responses by default
            response.headers.setdefault("Cache-Control", "no-store")
            if not path.endswith(_DOC_SUFFIXES):
                response.headers.setdefault(
                    "Content-Security-Policy",
                    "default-src 'none'; frame-ancestors 'none'",
                )
        if self._settings.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"

        if not path.endswith("/health/live"):
            logger.info(
                f"{request.method} {path} -> {response.status_code}",
                extra={
                    "extra_data": {
                        "method": request.method,
                        "path": path,
                        "status_code": response.status_code,
                        "duration_ms": duration_ms,
                    }
                },
            )
        return response
