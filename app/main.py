"""FastAPI application entrypoint for BookNest REST API (<= 60 lines)."""

import logging

from fastapi import FastAPI

from app.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import InMemoryRateLimitMiddleware, RequestLoggingMiddleware
from app.repositories import AuthorRepository, BookRepository
from app.routers import authors_router, books_router, health_router

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


def create_app(*, seed_data: bool = True) -> FastAPI:
    """Create and configure the BookNest FastAPI application instance."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "REST API книжного клуба университета BookNest (Лабораторная работа 7). "
            "Ресурсы: книги и авторы с полным CRUD, фильтрацией, сортировкой и пагинацией."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    application.state.author_repo = AuthorRepository(seed=seed_data)
    application.state.book_repo = BookRepository(seed=seed_data)

    application.add_middleware(InMemoryRateLimitMiddleware)
    application.add_middleware(RequestLoggingMiddleware)
    register_exception_handlers(application)

    application.include_router(health_router)
    application.include_router(books_router, prefix=settings.api_v1_prefix)
    application.include_router(authors_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
