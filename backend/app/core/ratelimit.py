"""Small in-memory sliding-window rate limiter (per client IP), used as a FastAPI dependency.

Enough for a single-instance deployment; behind several instances use a shared store instead.
"""

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request

from app.core.errors import AppError


class RateLimitedError(AppError):
    status_code = 429
    code = "rate_limited"


class RateLimiter:
    def __init__(self, name: str, per_minute: int):
        self.name, self.per_minute = name, per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, client: str, limit: int | None = None) -> None:
        limit = limit or self.per_minute
        now = time.monotonic()
        with self._lock:
            q = self._hits[client]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= limit:
                raise RateLimitedError(
                    "Too many requests. Please wait a minute.", details={"limit_per_minute": limit}
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def client_id(request: Request) -> str:
    return request.client.host if request.client else "unknown"


chat_limiter = RateLimiter("chat", 20)
sync_limiter = RateLimiter("sync", 3)
