"""Sliding-window rate limiter backed by Redis with in-memory dev/test fallback."""

from __future__ import annotations

import threading
import time
from collections import deque

from app.core.exceptions import RateLimitError
from app.core.redis_client import CacheBackend, get_cache


class RateLimiter:
    """Thread-safe sliding-window rate limiter."""

    def __init__(self, cache: CacheBackend | None = None) -> None:
        self._explicit_cache = cache
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    @property
    def _cache(self) -> CacheBackend:
        return self._explicit_cache or get_cache()

    def check(self, key: str, *, limit: int, window_seconds: int) -> None:
        """Raise RateLimitError if key exceeds limit within window_seconds."""
        if limit <= 0:
            return
        now = time.time()
        window_start = now - window_seconds

        client = self._cache.client
        if client is not None:
            redis_key = f"rl:{key}"
            try:
                pipe = client.pipeline()
                pipe.zremrangebyscore(redis_key, 0, window_start)
                pipe.zadd(redis_key, {f"{now}:{time.monotonic_ns()}": now})
                pipe.zcard(redis_key)
                pipe.expire(redis_key, window_seconds + 5)
                results = pipe.execute()
                count = int(results[2])
                if count > limit:
                    raise RateLimitError(retry_after=window_seconds)
                return
            except RateLimitError:
                raise
            except Exception:
                # Fall through to local window only if Redis call errors
                pass

        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= window_start:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])))
                raise RateLimitError(retry_after=retry_after)
            bucket.append(now)

    def reset(self) -> None:
        """Clear in-memory buckets (used by automated tests)."""
        with self._lock:
            self._buckets.clear()


_limiter: RateLimiter | None = None


def get_rate_limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = RateLimiter()
    return _limiter
