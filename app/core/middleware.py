"""HTTP middleware for X-Request-ID logging (with timing) and in-memory rate limiting."""

import logging
import time
import uuid
from collections import defaultdict, deque

from fastapi import status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from app.config import settings
from app.core.request_context import get_request_id, request_id_var
from app.schemas.common import ErrorResponse

logger = logging.getLogger("booknest.http")

MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Assigns X-Request-ID, logs every HTTP request with timing, and returns X-Request-ID."""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        token = request_id_var.set(req_id)
        request.state.request_id = req_id
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = (time.perf_counter() - start) * 1000.0
            request_id_var.reset(token)

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = f"{duration_ms:.2f}"
        logger.info(
            "[request_id=%s] %s %s -> %d (%.2f ms)",
            req_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response


class InMemoryRateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window in-memory rate limiter for /auth/token (5/5min) and mutating endpoints."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._auth_hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        if not settings.rate_limit_enabled or request.method not in MUTATING_METHODS:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()

        auth_token_path = f"{settings.api_v1_prefix}/auth/token"
        if request.method == "POST" and request.url.path == auth_token_path:
            auth_window = settings.auth_rate_limit_window_seconds
            auth_timestamps = self._auth_hits[client_ip]
            while auth_timestamps and (now - auth_timestamps[0]) > auth_window:
                auth_timestamps.popleft()
            if len(auth_timestamps) >= settings.auth_rate_limit_max_requests:
                payload = ErrorResponse(
                    code="RATE_LIMIT_EXCEEDED",
                    message=(
                        "Слишком много попыток входа "
                        f"({settings.auth_rate_limit_max_requests} за {auth_window} сек). "
                        "Повторите позже."
                    ),
                    request_id=get_request_id(),
                )
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content=payload.model_dump(),
                )
            auth_timestamps.append(now)
            return await call_next(request)

        window = settings.rate_limit_window_seconds
        timestamps = self._hits[client_ip]

        while timestamps and (now - timestamps[0]) > window:
            timestamps.popleft()

        if len(timestamps) >= settings.rate_limit_max_requests:
            payload = ErrorResponse(
                code="RATE_LIMIT_EXCEEDED",
                message=(
                    f"Превышен лимит изменяющих запросов "
                    f"({settings.rate_limit_max_requests} за {window} сек)."
                ),
                request_id=get_request_id(),
            )
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content=payload.model_dump(),
            )

        timestamps.append(now)
        return await call_next(request)
