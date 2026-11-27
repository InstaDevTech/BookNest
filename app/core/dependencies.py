"""Reusable FastAPI dependencies: pagination, multi-field sorting, and repositories."""

from fastapi import Query, Request

from app.core.exceptions import DomainValidationError
from app.repositories.author_repository import AuthorRepository
from app.repositories.book_repository import BookRepository


class PaginationParams:
    """Reusable pagination dependency shared across collection endpoints."""

    def __init__(
        self,
        page: int = Query(
            default=1,
            ge=1,
            description="Номер страницы (начиная с 1)",
            examples=[1],
        ),
        size: int = Query(
            default=10,
            ge=1,
            le=100,
            description="Количество элементов на странице (от 1 до 100)",
            examples=[10],
        ),
    ) -> None:
        self.page = page
        self.size = size

    @property
    def offset(self) -> int:
        """Zero-based slice offset computed from page and size."""
        return (self.page - 1) * self.size

    @property
    def limit(self) -> int:
        """Maximum number of items to return."""
        return self.size


def parse_sort_param(
    sort: str | None,
    allowed_fields: frozenset[str],
) -> list[tuple[str, bool]]:
    """Parse and validate a comma-separated multi-field sort parameter.

    Example: ``-year,title`` -> ``[("year", True), ("title", False)]``.
    Raises DomainValidationError (HTTP 422) if any field is not in ``allowed_fields``.
    """
    if sort is None or not sort.strip():
        return [("id", False)]

    specs: list[tuple[str, bool]] = []
    for raw_token in sort.split(","):
        token = raw_token.strip()
        if not token:
            continue
        descending = token.startswith("-")
        field_name = token[1:] if token[0] in ("+", "-") else token
        if field_name not in allowed_fields:
            allowed_list = ", ".join(sorted(allowed_fields))
            raise DomainValidationError(
                f"Недопустимое поле сортировки «{field_name}». "
                f"Допустимые поля: {allowed_list} (префикс '-' для убывания).",
                field="sort",
            )
        specs.append((field_name, descending))

    return specs or [("id", False)]


def get_author_repository(request: Request) -> AuthorRepository:
    """Provide the AuthorRepository stored on app.state (overridable in tests)."""
    repo: AuthorRepository = request.app.state.author_repo
    return repo


def get_book_repository(request: Request) -> BookRepository:
    """Provide the BookRepository stored on app.state (overridable in tests)."""
    repo: BookRepository = request.app.state.book_repo
    return repo
