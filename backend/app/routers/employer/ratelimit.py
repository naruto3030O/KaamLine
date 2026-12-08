"""Tiny in-memory sliding-window rate limiter (single process; fine for the prototype)."""
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.auth import ApiError


class RateLimiter:
    def __init__(self, max_calls: int, per_seconds: int, code: str = "RATE_LIMITED"):
        self.max_calls, self.per_seconds, self.code = max_calls, per_seconds, code
        self.hits: dict[str, deque] = defaultdict(deque)

    def __call__(self, request: Request) -> None:
        key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > self.per_seconds:
            q.popleft()
        if len(q) >= self.max_calls:
            raise ApiError(self.code, "Too many attempts. Please wait a minute and try again.", 429)
        q.append(now)

    def reset(self) -> None:
        self.hits.clear()


login_limiter = RateLimiter(10, 60)
signup_limiter = RateLimiter(10, 60)
submit_limiter = RateLimiter(10, 60)
