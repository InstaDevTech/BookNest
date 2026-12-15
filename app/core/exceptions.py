"""Centralized domain exceptions and unified JSON error handlers (with request_id)."""

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.request_context import get_request_id
from app.schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger("booknest.errors")


class AppError(Exception):
    """Base application error translated into a standardized ErrorResponse."""

    def __init__(
        self,
        *,
        status_code: int,
        error: str,
        message: str,
        details: list[ErrorDetail] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = error
        self.message = message
        self.details = details or []
        self.headers = headers or {}


class UnauthorizedError(AppError):
    """Raised when authentication credentials are missing or invalid (HTTP 401)."""

    def __init__(self, message: str = "Требуется аутентификация") -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error="UNAUTHORIZED",
            message=message,
            headers={"WWW-Authenticate": "Bearer"},
        )


class ForbiddenError(AppError):
    """Raised when an authenticated user lacks required permissions (HTTP 403)."""

    def __init__(self, message: str = "Недостаточно прав для выполнения операции") -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            error="FORBIDDEN",
            message=message,
        )


class NotFoundError(AppError):
    """Raised when a requested resource does not exist (HTTP 404)."""

    def __init__(self, resource: str, resource_id: int | str) -> None:
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error="NOT_FOUND",
            message=f"{resource} с идентификатором {resource_id} не найден(а)",
        )


class ConflictError(AppError):
    """Raised when an operation violates a uniqueness or domain constraint (HTTP 409)."""

    def __init__(self, message: str, field: str | None = None) -> None:
        details = [ErrorDetail(field=field, message=message)] if field else []
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            error="CONFLICT",
            message=message,
            details=details,
        )


class DomainValidationError(AppError):
    """Raised when a merged domain state fails validation rules (HTTP 422)."""

    def __init__(self, message: str, field: str | None = None) -> None:
        details = [ErrorDetail(field=field, message=message)] if field else []
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error="VALIDATION_ERROR",
            message=message,
            details=details,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach centralized exception handlers so every error follows ErrorResponse."""

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        req_id = get_request_id()
        payload = ErrorResponse(
            code=exc.code,
            message=exc.message,
            details=exc.details,
            request_id=req_id,
        )
        headers = {**exc.headers, "X-Request-ID": req_id}
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        req_id = get_request_id()
        details: list[ErrorDetail] = []
        for err in exc.errors():
            loc = [str(part) for part in err.get("loc", ()) if part != "body"]
            field_name = ".".join(loc) if loc else None
            details.append(ErrorDetail(field=field_name, message=err.get("msg", "Invalid value")))

        payload = ErrorResponse(
            code="VALIDATION_ERROR",
            message="Ошибка валидации входных данных",
            details=details,
            request_id=req_id,
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=payload.model_dump(),
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        req_id = get_request_id()
        payload = ErrorResponse(
            code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
            details=[],
            request_id=req_id,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(),
            headers={"X-Request-ID": req_id},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = get_request_id()
        logger.exception(
            "[request_id=%s] Unhandled error on %s %s: %s",
            req_id,
            request.method,
            request.url.path,
            exc,
        )
        payload = ErrorResponse(
            code="INTERNAL_SERVER_ERROR",
            message="Внутренняя ошибка сервера. Повторите попытку позже.",
            details=[],
            request_id=req_id,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
            headers={"X-Request-ID": req_id},
        )
