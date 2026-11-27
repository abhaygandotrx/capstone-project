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

    def reset(self) -> None:
        with self._lock:
            self._local.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def enforce(request: Request, scope: str, limit: int, window_seconds: int = 60) -> None:
    allowed, retry_after = limiter.hit(f"{scope}:{client_ip(request)}", limit, window_seconds)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )
