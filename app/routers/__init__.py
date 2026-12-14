"""API routers for BookNest."""

from app.routers.authors import router as authors_router
from app.routers.books import router as books_router
from app.routers.health import router as health_router
from app.routers.loans import router as loans_router

__all__ = ["authors_router", "books_router", "health_router", "loans_router"]
