"""Reusable FastAPI dependencies: DB session, pagination, auth, RBAC, and ownership."""

from collections.abc import Callable, Generator
from typing import Annotated

from fastapi import Depends, Path, Query, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.core.exceptions import (
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from app.core.security import decode_token
from app.models.loan import Loan
from app.models.user import User
from app.repositories.author_repository import AuthorRepository
from app.repositories.book_repository import BookRepository
from app.repositories.loan_repository import LoanRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import UserRole
from app.services.auth_service import AuthService
from app.services.author_service import AuthorService
from app.services.book_service import BookService
from app.services.loan_service import LoanService

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.api_v1_prefix}/auth/token",
    auto_error=False,
)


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
        return (self.page - 1) * self.size

    @property
    def limit(self) -> int:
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


# --- Auth Dependency 1: Authentication (401) ---
def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Validate Bearer access JWT and return the active User entity (HTTP 401 otherwise)."""
    if not token:
        raise UnauthorizedError("Требуется токен доступа (Authorization: Bearer)")

    claims = decode_token(token, expected_type="access")
    user = UserRepository(db).get_by_id(claims.sub)
    if user is None or not user.is_active:
        raise UnauthorizedError("Пользователь не найден или деактивирован")
    return user


# --- Auth Dependency 2: Role-Based Authorization (403) ---
def require_role(*allowed_roles: UserRole) -> Callable[..., User]:
    """Dependency factory verifying that current_user holds one of allowed_roles (HTTP 403)."""

    def _role_checker(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if current_user.role not in allowed_roles:
            raise ForbiddenError("Недостаточно прав для выполнения данной операции")
        return current_user

    return _role_checker


# --- Auth Dependency 3: Object-Level Ownership Check (404 on foreign resource, not 403) ---
def get_owned_loan(
    loan_id: Annotated[int, Path(ge=1, description="Идентификатор выдачи", examples=[1])],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Loan:
    """Fetch a loan and enforce ownership: returns 404 (not 403) for another user's loan."""
    loan = LoanRepository(db).get_by_id(loan_id)
    if loan is None:
        raise NotFoundError("Выдача", loan_id)
    if current_user.role != "librarian" and loan.user_id != current_user.id:
        # Deliberately return 404 instead of 403 to prevent IDOR enumeration
        raise NotFoundError("Выдача", loan_id)
    return loan


def get_auth_service(db: Annotated[Session, Depends(get_db)]) -> AuthService:
    return AuthService(session=db, user_repo=UserRepository(db))


def get_author_service(db: Annotated[Session, Depends(get_db)]) -> AuthorService:
    return AuthorService(
        session=db,
        author_repo=AuthorRepository(db),
        book_repo=BookRepository(db),
    )


def get_book_service(db: Annotated[Session, Depends(get_db)]) -> BookService:
    return BookService(
        session=db,
        book_repo=BookRepository(db),
        author_repo=AuthorRepository(db),
        loan_repo=LoanRepository(db),
    )


def get_loan_service(db: Annotated[Session, Depends(get_db)]) -> LoanService:
    return LoanService(
        session=db,
        loan_repo=LoanRepository(db),
        book_repo=BookRepository(db),
    )
