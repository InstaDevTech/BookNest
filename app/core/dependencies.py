"""Reusable FastAPI dependencies: per-request DB session, pagination, sort, and services."""

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Query, Request
from sqlalchemy.orm import Session, sessionmaker

from app.core.exceptions import DomainValidationError
from app.repositories.author_repository import AuthorRepository
from app.repositories.book_repository import BookRepository
from app.repositories.loan_repository import LoanRepository
from app.services.author_service import AuthorService
from app.services.book_service import BookService
from app.services.loan_service import LoanService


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
    """Parse and validate a comma-separated multi-field sort parameter."""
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


def get_db(request: Request) -> Generator[Session, None, None]:
    """Provide one SQLAlchemy Session per HTTP request (closed automatically)."""
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def get_author_service(db: Annotated[Session, Depends(get_db)]) -> AuthorService:
    """Construct AuthorService with per-request repositories."""
    return AuthorService(
        session=db,
        author_repo=AuthorRepository(db),
        book_repo=BookRepository(db),
    )


def get_book_service(db: Annotated[Session, Depends(get_db)]) -> BookService:
    """Construct BookService with per-request repositories."""
    return BookService(
        session=db,
        book_repo=BookRepository(db),
        author_repo=AuthorRepository(db),
        loan_repo=LoanRepository(db),
    )


def get_loan_service(db: Annotated[Session, Depends(get_db)]) -> LoanService:
    """Construct LoanService with per-request repositories."""
    return LoanService(
        session=db,
        loan_repo=LoanRepository(db),
        book_repo=BookRepository(db),
    )
