"""Pydantic schemas for BookNest API."""

from app.schemas.author import AuthorCreate, AuthorRead, AuthorUpdate
from app.schemas.book import BookCreate, BookGenre, BookRead, BookUpdate
from app.schemas.common import ErrorDetail, ErrorResponse, HealthResponse, PaginatedResponse

__all__ = [
    "AuthorCreate",
    "AuthorRead",
    "AuthorUpdate",
    "BookCreate",
    "BookGenre",
    "BookRead",
    "BookUpdate",
    "ErrorDetail",
    "ErrorResponse",
    "HealthResponse",
    "PaginatedResponse",
]
