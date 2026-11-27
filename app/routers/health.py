"""Health check endpoint router."""

from fastapi import APIRouter, status

from app.config import settings
from app.schemas.common import HealthResponse

router = APIRouter(tags=["System"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Проверка работоспособности сервиса",
    description="Возвращает текущий статус работы BookNest API и версию приложения.",
)
def health_check() -> HealthResponse:
    """Return service health metadata."""
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
    )
