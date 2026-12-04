"""
StadiumIQ — FastAPI Middleware
Request logging, rate limiting, and error handling middleware.
"""
from __future__ import annotations
import logging
import time
import uuid
from collections import defaultdict
from typing import Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings

log = logging.getLogger(__name__)
settings = get_settings()


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Structured request/response logging with request IDs."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = str(uuid.uuid4())[:8]
        request.state.request_id = request_id
        start = time.monotonic()

        log.info(
            "→ %s %s  request_id=%s  ip=%s",
            request.method, request.url.path, request_id,
            request.client.host if request.client else "unknown",
        )

        response = await call_next(request)

        duration_ms = int((time.monotonic() - start) * 1000)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = f"{duration_ms}ms"

        log.info(
            "← %s %s  status=%s  duration=%dms  request_id=%s",
            request.method, request.url.path,
            response.status_code, duration_ms, request_id,
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Simple in-process sliding-window rate limiter.
    In production, use Redis-backed rate limiting via Cloud Memorystore.
    """

    def __init__(self, app, window_seconds: int = 60):
        super().__init__(app)
        self.window = window_seconds
        # {ip: [(timestamp, path), ...]}
        self._hits: dict[str, list[float]] = defaultdict(list)

    def _get_limit(self, request: Request) -> int:
        auth = request.headers.get("Authorization", "")
        if not auth:
            return settings.rate_limit_anonymous
        # Simple heuristic: bearer tokens for operators are longer
        if len(auth) > 200:
            return settings.rate_limit_operator
        return settings.rate_limit_registered

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in ("/health", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)

        ip = request.client.host if request.client else "unknown"
        now = time.time()
        limit = self._get_limit(request)

        # Purge old hits outside window
        self._hits[ip] = [t for t in self._hits[ip] if now - t < self.window]

        if len(self._hits[ip]) >= limit:
            log.warning("Rate limit exceeded for IP %s (%d/%d)", ip, len(self._hits[ip]), limit)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "Rate limit exceeded",
                    "detail": f"Max {limit} requests per {self.window}s. Please slow down.",
                },
                headers={"Retry-After": str(self.window)},
            )

        self._hits[ip].append(now)
        return await call_next(request)


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all exception handler — returns structured JSON error responses."""
    request_id = getattr(request.state, "request_id", "unknown")
    log.exception("Unhandled exception  request_id=%s: %s", request_id, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal server error",
            "detail": str(exc) if not settings.is_production else "An unexpected error occurred.",
            "request_id": request_id,
        },
    )
