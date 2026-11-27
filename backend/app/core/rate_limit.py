"""Fixed-window rate limiter backed by Redis, with an in-process fallback if Redis is unreachable."""

import threading
import time
from collections import defaultdict

import redis
from fastapi import HTTPException, Request, status

from app.core.redis import get_redis


class RateLimiter:
    def __init__(self) -> None:
        self._local: dict[str, tuple[int, float]] = defaultdict(lambda: (0, 0.0))
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        """Record one hit; return (allowed, retry_after_seconds)."""
        client = get_redis()
        bucket = int(time.time() // window_seconds)
        full_key = f"ratelimit:{key}:{bucket}"
        if client is not None:
            try:
                pipe = client.pipeline()
                pipe.incr(full_key)
                pipe.expire(full_key, window_seconds)
                count, _ = pipe.execute()
                return count <= limit, window_seconds - int(time.time() % window_seconds)
            except redis.RedisError:
                pass  # fall through to the in-process limiter
        with self._lock:
            count, _ = self._local[full_key]
            self._local[full_key] = (count + 1, time.time())
            if len(self._local) > 10_000:
                self._local.clear()
            return count + 1 <= limit, window_seconds - int(time.time() % window_seconds)

    def current(self, key: str, window_seconds: int = 60) -> int:
        """Hits recorded for `key` in the current window, without recording a new one."""
        full_key = f"ratelimit:{key}:{int(time.time() // window_seconds)}"
        client = get_redis()
        if client is not None:
            try:
                return int(client.get(full_key) or 0)
            except redis.RedisError:
                pass
        with self._lock:
            return self._local.get(full_key, (0, 0.0))[0]

    def reset(self) -> None:
        with self._lock:
            self._local.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _too_many(retry_after: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many requests. Please try again later.",
        headers={"Retry-After": str(retry_after)},
    )


def check_failures(request: Request, scope: str, limit: int, window_seconds: int = 60) -> None:
    """Block when recent *failures* reached the limit (brute-force protection that never locks out
    legitimate users who sign in successfully)."""
    if limiter.current(f"{scope}:{client_ip(request)}", window_seconds) >= limit:
        raise _too_many(window_seconds - int(time.time() % window_seconds))


def record_failure(request: Request, scope: str, limit: int, window_seconds: int = 60) -> None:
    limiter.hit(f"{scope}:{client_ip(request)}", limit, window_seconds)


def enforce(request: Request, scope: str, limit: int, window_seconds: int = 60) -> None:
    allowed, retry_after = limiter.hit(f"{scope}:{client_ip(request)}", limit, window_seconds)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )
