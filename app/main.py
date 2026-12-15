"""FastAPI application entrypoint for BookNest REST API (<= 60 lines)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import InMemoryRateLimitMiddleware, RequestLoggingMiddleware
from app.db.session import build_engine, build_session_factory
from app.routers import auth_router, authors_router, books_router, health_router, loans_router

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


def create_app(*, database_url: str | None = None, sql_echo: bool | None = None) -> FastAPI:
    """Create and configure the BookNest FastAPI application with JWT auth and CORS."""
    engine = build_engine(
        database_url or settings.database_url,
        echo=settings.sql_echo if sql_echo is None else sql_echo,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    application = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
    application.state.engine = engine
    application.state.session_factory = build_session_factory(engine)

    application.add_middleware(InMemoryRateLimitMiddleware)
    application.add_middleware(RequestLoggingMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_exception_handlers(application)

    application.include_router(health_router)
    for router in (auth_router, books_router, authors_router, loans_router):
        application.include_router(router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
