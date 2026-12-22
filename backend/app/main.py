"""FastAPI application factory, exception handlers, CORS, and lifespan."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.database import init_database
from app.core.exceptions import AppError
from app.core.logging import configure_logging, request_id_ctx
from app.core.redis_client import configure_cache
from app.middleware.security import (
    MaxBodySizeMiddleware,
    RequestContextAndSecurityMiddleware,
    SelectiveGZipMiddleware,
)

logger = logging.getLogger(__name__)


def _error_payload(code: str, message: str, details: list[dict] | None = None) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
            "request_id": request_id_ctx.get(),
        }
    }


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()
    configure_logging(settings.environment, settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_database(settings)
        configure_cache(settings)
        logger.info(
            "Cadence API started",
            extra={
                "extra_data": {
                    "environment": settings.environment,
                    "google_oauth_configured": settings.google_oauth_configured,
                    "smtp_configured": settings.smtp_configured,
                }
            },
        )
        yield
        logger.info("Cadence API shutting down")

    docs_url = f"{settings.api_v1_prefix}/docs" if settings.enable_docs else None
    redoc_url = f"{settings.api_v1_prefix}/redoc" if settings.enable_docs else None
    openapi_url = f"{settings.api_v1_prefix}/openapi.json" if settings.enable_docs else None

    app = FastAPI(
        title=f"{settings.app_name} API",
        version=settings.app_version,
        description="Production REST API for Cadence — a multi-tenant progress tracker SaaS platform.",
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )

    if settings_override is not None:
        # Ensure dependency overrides see the custom settings instance
        app.dependency_overrides[get_settings] = lambda: settings_override

    # Middleware order (last added runs outermost on incoming requests):
    app.add_middleware(SelectiveGZipMiddleware, minimum_size=1024)
    app.add_middleware(MaxBodySizeMiddleware, max_bytes=6 * 1024 * 1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-CSRF-Token", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )
    app.add_middleware(RequestContextAndSecurityMiddleware, settings=settings)

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.code, exc.message, exc.details),
            headers=exc.headers or None,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        details = []
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            details.append(
                {
                    "field": ".".join(loc) or "request",
                    "issue": str(err.get("msg", "Invalid value.")).replace("Value error, ", ""),
                }
            )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_payload(
                "validation_error",
                details[0]["issue"] if details else "Request validation failed.",
                details,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(f"http_{exc.status_code}", str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception", exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                "internal_error",
                "An unexpected server error occurred. Please try again later.",
            ),
        )

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
