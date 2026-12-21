"""HTTP middleware: request ID correlation, structured access logging, and security headers."""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import Settings
from app.core.logging import request_id_ctx

logger = logging.getLogger("cadence.http")


class RequestContextAndSecurityMiddleware(BaseHTTPMiddleware):
    """Attach request IDs, log request summaries, and inject strict security headers."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self._settings = settings

    async def dispatch(self, request: Request, call_next) -> Response:
        incoming_id = request.headers.get("X-Request-ID")
        request_id = incoming_id[:64] if incoming_id and incoming_id.replace("-", "").isalnum() else f"req_{uuid.uuid4().hex[:20]}"
        token = request_id_ctx.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            request_id_ctx.reset(token)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["X-XSS-Protection"] = "0"
        if request.url.path.startswith(self._settings.api_v1_prefix):
            # Disable intermediary caching of authenticated API responses by default
            response.headers.setdefault("Cache-Control", "no-store")
        if self._settings.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"

        if not request.url.path.endswith("/health/live"):
            logger.info(
                f"{request.method} {request.url.path} -> {response.status_code}",
                extra={
                    "extra_data": {
                        "method": request.method,
                        "path": request.url.path,
                        "status_code": response.status_code,
                        "duration_ms": duration_ms,
                    }
                },
            )
        return response
