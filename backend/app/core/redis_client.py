"""Redis caching client with explicit fallback in non-production."""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any

import redis

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class CacheBackend:
    """Redis-backed JSON cache with safe in-memory fallback for dev/test."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client: redis.Redis | None = None
        self._lock = threading.Lock()
        self._memory: dict[str, tuple[float, str]] = {}
        self._mode: str = "uninitialized"
        self._retry_after: float = 0.0

    def _connect(self) -> redis.Redis | None:
        if not self._settings.redis_enabled or not self._settings.redis_url:
            self._mode = "disabled"
            return None
        if self._client is not None:
            return self._client
        if self._settings.environment != "production" and time.monotonic() < self._retry_after:
            return None
        try:
            client = redis.Redis.from_url(
                self._settings.redis_url,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
                decode_responses=True,
            )
            client.ping()
            self._client = client
            self._mode = "redis"
            self._retry_after = 0.0
            return client
        except Exception as exc:
            if self._settings.environment == "production":
                logger.error("Redis connection failed in production", extra={"extra_data": {"error": str(exc)}})
            else:
                logger.warning("Redis unavailable; using in-memory fallback", extra={"extra_data": {"error": str(exc)}})
                self._retry_after = time.monotonic() + 15.0
            self._client = None
            self._mode = "fallback"
            return None

    @property
    def client(self) -> redis.Redis | None:
        return self._connect()

    def status(self) -> str:
        """Report Redis health status without raising."""
        if not self._settings.redis_enabled or not self._settings.redis_url:
            return "disabled"
        try:
            if self._client is None:
                c = self._connect()
                if c is None:
                    return "unavailable"
            else:
                self._client.ping()
            return "connected"
        except Exception:
            self._client = None
            return "unavailable"

    def get_json(self, key: str) -> Any | None:
        c = self._connect()
        if c is not None:
            try:
                raw = c.get(key)
                return json.loads(raw) if raw else None
            except Exception:
                self._client = None
        with self._lock:
            entry = self._memory.get(key)
            if not entry:
                return None
            expires_at, raw = entry
            if time.monotonic() > expires_at:
                self._memory.pop(key, None)
                return None
            return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = ttl_seconds or self._settings.cache_default_ttl_seconds
        payload = json.dumps(value, default=str)
        c = self._connect()
        if c is not None:
            try:
                c.setex(key, ttl, payload)
                return
            except Exception:
                self._client = None
        with self._lock:
            self._memory[key] = (time.monotonic() + ttl, payload)

    def delete_prefix(self, prefix: str) -> None:
        c = self._connect()
        if c is not None:
            try:
                keys = list(c.scan_iter(match=f"{prefix}*", count=100))
                if keys:
                    c.delete(*keys)
            except Exception:
                self._client = None
        with self._lock:
            to_remove = [k for k in self._memory if k.startswith(prefix)]
            for k in to_remove:
                self._memory.pop(k, None)

    def clear_memory(self) -> None:
        with self._lock:
            self._memory.clear()


_cache_backend: CacheBackend | None = None


def configure_cache(settings: Settings) -> CacheBackend:
    """Reinitialize global cache backend (used by app factory and tests)."""
    global _cache_backend
    _cache_backend = CacheBackend(settings)
    return _cache_backend


def get_cache() -> CacheBackend:
    global _cache_backend
    if _cache_backend is None:
        _cache_backend = CacheBackend()
    return _cache_backend
