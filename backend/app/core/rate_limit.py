"""In-memory sliding-window rate limiter for API abuse prevention."""

import asyncio
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import HTTPException, status


class SlidingWindowRateLimiter:
    """Thread-safe/async-safe per-key sliding-window rate limiter."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check(self, key: str, limit_override: int | None = None) -> Tuple[bool, int]:
        limit = limit_override or self.max_requests
        now = time.monotonic()
        cutoff = now - self.window_seconds

        async with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            return True, max(0, limit - len(bucket))

    async def enforce(self, key: str, limit_override: int | None = None) -> None:
        allowed, retry_after = await self.check(key, limit_override=limit_override)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait before retrying.",
                headers={"Retry-After": str(retry_after)},
            )
