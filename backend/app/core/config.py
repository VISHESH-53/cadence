"""Application configuration with strict environment separation."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "Cadence"
    app_version: str = "1.0.0"
    environment: Literal["development", "testing", "production"] = "development"
    debug: bool = False
    enable_docs: bool = True
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # URLs & CORS
    frontend_url: str = "http://localhost:3000"
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Database & Redis
    database_url: str = "postgresql+psycopg://cadence:cadence@localhost:5432/cadence"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle_seconds: int = 1800
    db_echo: bool = False

    redis_url: str | None = "redis://localhost:6379/0"
    redis_enabled: bool = True
    cache_default_ttl_seconds: int = 60

    # Security & Tokens
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    jwt_issuer: str = "cadence-api"
    jwt_audience: str = "cadence-web"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    refresh_token_remember_days: int = 30
    email_verification_expire_hours: int = 24
    password_reset_expire_minutes: int = 60

    # Argon2id tuning (OWASP-aligned; overridden lower only in automated tests)
    argon2_time_cost: int = 2
    argon2_memory_cost: int = 65536
    argon2_parallelism: int = 1

    # Cookies
    access_cookie_name: str = "cadence_access"
    refresh_cookie_name: str = "cadence_refresh"
    csrf_cookie_name: str = "cadence_csrf"
    cookie_domain: str | None = None
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # Brute-force & Rate Limiting
    max_failed_login_attempts: int = 5
    lockout_minutes: int = 15
    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 12
    rate_limit_api_per_minute: int = 120
    rate_limit_password_reset_per_hour: int = 6

    # Google OAuth 2.0
    google_client_id: str | None = None
    google_client_secret: str | None = None

    # SMTP Email
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = True
    smtp_from_email: str = "noreply@cadence.app"
    smtp_from_name: str = "Cadence"

    # Uploads
    upload_dir: str = str(Path(__file__).resolve().parents[2] / "uploads")
    max_avatar_bytes: int = 2 * 1024 * 1024  # 2 MiB

    # Celery
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None

    # AI LifeOS (Provider-independent; credentials never exposed to frontend)
    ai_provider: str = ""
    ai_api_key: str | None = None
    ai_model: str | None = None
    ai_fallback_model: str | None = None
    ai_base_url: str | None = None
    ai_timeout_seconds: float = 45.0
    ai_max_retries: int = 2
    ai_rate_limit_per_minute: int = 20
    ai_cost_input_per_1m: float = 0.0
    ai_cost_output_per_1m: float = 0.0

    # Field-level encryption (falls back to HKDF derived from SECRET_KEY)
    data_encryption_key: str | None = None

    # Optional Travel Routing (Google Maps Routes API)
    google_maps_api_key: str | None = None
    google_maps_base_url: str = "https://routes.googleapis.com"

    # Free Scheduled Automation Secret (for GitHub Actions / external cron -> /internal/cron/tick)
    cron_secret: str | None = None

    # Optional Permanent Avatar Storage (Cloudflare R2 / S3-compatible SigV4)
    storage_bucket: str | None = None
    storage_endpoint_url: str | None = None
    storage_region: str = "auto"
    storage_access_key_id: str | None = None
    storage_secret_access_key: str | None = None
    storage_public_base_url: str | None = None

    # Optional Web Push (VAPID)
    vapid_public_key: str | None = None
    vapid_private_key: str | None = None
    vapid_subject: str = "mailto:noreply@cadence.app"

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize provider-supplied postgres:// or postgresql:// URLs to psycopg v3."""
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @field_validator("secret_key")
    @classmethod
    def validate_secret_key_length(cls, value: str) -> str:
        if len(value) < 16:
            raise ValueError("SECRET_KEY must be at least 16 characters long")
        return value

    @model_validator(mode="after")
    def validate_production_settings(self) -> Settings:
        if self.environment == "production":
            insecure_markers = ("change-me", "changeme", "secret", "dev-only", "placeholder")
            lowered = self.secret_key.lower()
            if len(self.secret_key) < 32 or any(marker in lowered for marker in insecure_markers):
                raise ValueError(
                    "Production SECRET_KEY must be at least 32 chars and not a placeholder."
                )
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production.")
            if self.debug:
                raise ValueError("DEBUG must be false in production.")
            if self.database_url.startswith("sqlite"):
                raise ValueError("Production DATABASE_URL must point to PostgreSQL, not SQLite.")
            if not self.redis_url:
                raise ValueError("Production REDIS_URL must be configured.")
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be true when COOKIE_SAMESITE='none'.")
        if not self.celery_broker_url:
            self.celery_broker_url = self.redis_url or "memory://"
        if not self.celery_result_backend:
            self.celery_result_backend = self.redis_url or "cache+memory://"
        return self

    @property
    def cors_origins(self) -> list[str]:
        origins = [origin.strip().rstrip("/") for origin in self.allowed_origins.split(",") if origin.strip()]
        frontend = self.frontend_url.rstrip("/")
        if frontend and frontend not in origins:
            origins.append(frontend)
        return origins

    @property
    def google_oauth_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_id.strip())

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_host.strip())

    @property
    def ai_configured(self) -> bool:
        provider = (self.ai_provider or "").strip().lower()
        if provider == "ollama":
            return bool(self.ai_base_url and self.ai_base_url.strip())
        return bool(self.ai_api_key and self.ai_api_key.strip() and (provider or self.ai_base_url))

    @property
    def routing_configured(self) -> bool:
        return bool(self.google_maps_api_key and self.google_maps_api_key.strip())

    @property
    def r2_storage_configured(self) -> bool:
        return bool(
            self.storage_bucket
            and self.storage_access_key_id
            and self.storage_secret_access_key
            and self.storage_public_base_url
        )

    @property
    def google_calendar_configured(self) -> bool:
        return bool(
            self.google_client_id
            and self.google_client_id.strip()
            and self.google_client_secret
            and self.google_client_secret.strip()
        )

    @property
    def push_configured(self) -> bool:
        return bool(self.vapid_public_key and self.vapid_private_key)


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
