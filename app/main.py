"""FastAPI application entrypoint for BookNest REST API (<= 60 lines)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import InMemoryRateLimitMiddleware, RequestLoggingMiddleware
from app.db.session import build_engine, build_session_factory
from app.routers import authors_router, books_router, health_router, loans_router

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


def create_app(*, database_url: str | None = None, sql_echo: bool | None = None) -> FastAPI:
    """Create and configure the BookNest FastAPI application backed by PostgreSQL."""
    engine = build_engine(
        database_url or settings.database_url,
        echo=settings.sql_echo if sql_echo is None else sql_echo,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "REST API книжного клуба университета BookNest (PostgreSQL + SQLAlchemy + Alembic). "
            "Ресурсы: книги, авторы и выдачи с транзакциями и SQL-представлением просрочек."
        ),
        lifespan=lifespan,
    )
    application.state.engine = engine
    application.state.session_factory = build_session_factory(engine)

    application.add_middleware(InMemoryRateLimitMiddleware)
    application.add_middleware(RequestLoggingMiddleware)
    register_exception_handlers(application)

    application.include_router(health_router)
    application.include_router(books_router, prefix=settings.api_v1_prefix)
    application.include_router(authors_router, prefix=settings.api_v1_prefix)
    application.include_router(loans_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
