"""Common response and error schemas shared across API endpoints."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard pagination envelope for collection endpoints."""

    items: list[T] = Field(..., description="Список элементов на текущей странице")
    total: int = Field(..., ge=0, description="Общее количество элементов с учётом фильтров")
    page: int = Field(..., ge=1, description="Номер текущей страницы (начиная с 1)")
    size: int = Field(..., ge=1, le=100, description="Размер страницы")


class ErrorDetail(BaseModel):
    """Structured detail item for validation or domain errors."""

    field: str | None = Field(default=None, description="Имя поля, вызвавшего ошибку")
    message: str = Field(..., description="Человекочитаемое описание ошибки")


class ErrorResponse(BaseModel):
    """Unified error response format (code, message, details, request_id)."""

    code: str = Field(..., description="Машиночитаемый код ошибки")
    message: str = Field(..., description="Человекочитаемое описание проблемы")
    details: list[ErrorDetail] = Field(
        default_factory=list,
        description="Дополнительные сведения об ошибке по полям",
    )
    request_id: str = Field(..., description="Идентификатор запроса (совпадает с X-Request-ID)")


class HealthResponse(BaseModel):
    """Service health check response."""

    status: str = Field(..., examples=["ok"], description="Статус работоспособности сервиса")
    service: str = Field(..., examples=["BookNest API"], description="Название сервиса")
    version: str = Field(..., examples=["1.0.0"], description="Версия API")
