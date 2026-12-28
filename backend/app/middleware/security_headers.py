"""Security headers, request ID tracing, rate limiting, and timeout middleware."""

import asyncio
import hashlib
import uuid
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import Settings
from app.core.rate_limit import SlidingWindowRateLimiter


class SecurityAndTimeoutMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        settings: Settings,
        rate_limiter: SlidingWindowRateLimiter,
    ) -> None:
        super().__init__(app)
        self.settings = settings
        self.rate_limiter = rate_limiter

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id

        client_ip = request.client.host if request.client else "unknown"
        ip_hash = hashlib.sha256(client_ip.encode("utf-8")).hexdigest()[:16]
        request.state.ip_hash = ip_hash

        # Skip rate limiting for health probes
        if request.url.path not in {"/health", "/ready"}:
            allowed, retry_after = await self.rate_limiter.check(f"global:{ip_hash}")
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "rate_limit_exceeded",
                            "message": "Too many requests. Please slow down.",
                            "request_id": request_id,
                        }
                    },
                    headers={"Retry-After": str(retry_after), "X-Request-ID": request_id},
                )

        try:
            response = await asyncio.wait_for(
                call_next(request),
                timeout=self.settings.request_timeout_seconds,
            )
        except asyncio.TimeoutError:
            return JSONResponse(
                status_code=504,
                content={
                    "error": {
                        "code": "request_timeout",
                        "message": "The request exceeded the server timeout.",
                        "request_id": request_id,
                    }
                },
                headers={"X-Request-ID": request_id},
            )

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' https: data:; "
            "media-src 'self' https: blob:; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'"
        )
        return response
