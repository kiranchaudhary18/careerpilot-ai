"""Configurable API rate limiter (Redis-backed when REDIS_URL is set; honest single-process fallback).

NOTE: The in-process sliding-window fallback is strictly for local development or single-worker
deployments. Configure REDIS_URL in multi-worker production environments for shared limits.
"""

import logging
import threading
import time
from collections import deque

logger = logging.getLogger(__name__)


class SlidingWindowRateLimiter:
    """Single-process thread-safe sliding-window rate limiter (development/single-worker)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def check(self, key: str, *, limit: int, window_seconds: int = 60) -> tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return False, 0, retry_after
            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return True, remaining, 0


class RedisRateLimiter:
    """Shared Redis sliding-window counter when REDIS_URL is configured."""

    def __init__(self, redis_url: str) -> None:
        import redis  # type: ignore[import-not-found]

        self._client = redis.Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)

    def ping(self) -> bool:
        return bool(self._client.ping())

    def check(self, key: str, *, limit: int, window_seconds: int = 60) -> tuple[bool, int, int]:
        now = int(time.time())
        window_key = f"rl:{key}:{now // window_seconds}"
        pipe = self._client.pipeline()
        pipe.incr(window_key)
        pipe.expire(window_key, window_seconds + 1)
        count, _ = pipe.execute()
        if int(count) > limit:
            retry_after = max(1, window_seconds - (now % window_seconds))
            return False, 0, retry_after
        return True, max(0, limit - int(count)), 0


_local_limiter = SlidingWindowRateLimiter()
_redis_limiter: RedisRateLimiter | None = None
_redis_init_attempted = False


def get_rate_limiter(redis_url: str | None = None):
    """Return RedisRateLimiter when configured and reachable; otherwise honest local fallback."""
    global _redis_limiter, _redis_init_attempted
    if redis_url:
        if not _redis_init_attempted:
            _redis_init_attempted = True
            try:
                candidate = RedisRateLimiter(redis_url)
                candidate.ping()
                _redis_limiter = candidate
                logger.info("Rate limiter using shared Redis backend")
            except Exception:
                logger.warning(
                    "Redis unreachable or redis package missing; falling back to single-process rate limiter"
                )
        if _redis_limiter is not None:
            return _redis_limiter
    return _local_limiter


def reset_local_rate_limiter() -> None:
    _local_limiter.reset()
