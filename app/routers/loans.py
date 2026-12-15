"""REST API router for book loans with RBAC, object-ownership (IDOR) protection, and VIEW."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status

from app.core.dependencies import (
    PaginationParams,
    get_current_user,
    get_loan_service,
    get_owned_loan,
    require_role,
)
from app.models.loan import Loan
from app.models.user import User
from app.schemas.common import ErrorResponse, PaginatedResponse
from app.schemas.loan import LoanCreate, LoanRead, OverdueLoanRead
from app.services.loan_service import LoanService

router = APIRouter(prefix="/loans", tags=["Loans"])


@router.get(
    "",
    response_model=PaginatedResponse[LoanRead],
    status_code=status.HTTP_200_OK,
    summary="Список выдач книг (свои для member, все для librarian)",
    description="Читатель видит только свои выдачи; библиотекарь видит все выдачи каталога.",
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
    },
)
def list_loans(
    pagination: Annotated[PaginationParams, Depends()],
    loan_service: Annotated[LoanService, Depends(get_loan_service)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, Any]:
    """Return paginated loans scoped by role (own for member, all for librarian)."""
    items, total = loan_service.list_loans(
        current_user=current_user,
        offset=pagination.offset,
        limit=pagination.limit,
    )
    return {
        "items": items,
        "total": total,
        "page": pagination.page,
        "size": pagination.size,
    }


@router.get(
    "/overdue",
    response_model=PaginatedResponse[OverdueLoanRead],
    status_code=status.HTTP_200_OK,
    summary="Отчёт по просроченным выдачам (PostgreSQL VIEW v_overdue_loans, только librarian)",
    description=(
        "Читает просроченные выдачи из SQL-представления `v_overdue_loans` "
        "с количеством дней просрочки и контактами читателя. Доступно только роли `librarian`."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        403: {"model": ErrorResponse, "description": "Требуется роль librarian"},
    },
)
def list_overdue_loans(
    pagination: Annotated[PaginationParams, Depends()],
    loan_service: Annotated[LoanService, Depends(get_loan_service)],
    _librarian: Annotated[User, Depends(require_role("librarian"))],
) -> dict[str, Any]:
    """Return paginated overdue loan report rows from v_overdue_loans VIEW."""
    items, total = loan_service.list_overdue_loans(
        offset=pagination.offset,
        limit=pagination.limit,
    )
    return {
        "items": items,
        "total": total,
        "page": pagination.page,
        "size": pagination.size,
    }


@router.get(
    "/{loan_id}",
    response_model=LoanRead,
    status_code=status.HTTP_200_OK,
    summary="Детали выдачи по идентификатору (проверка владения)",
    description=(
        "Возвращает выдачу её владельцу или библиотекарю. "
        "При попытке доступа к чужой выдаче возвращает **404 Not Found** (а не 403), "
        "предотвращая перебор идентификаторов (IDOR)."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        404: {"model": ErrorResponse, "description": "Выдача не найдена"},
        422: {"model": ErrorResponse, "description": "Некорректный идентификатор"},
    },
)
def get_loan(
    loan: Annotated[Loan, Depends(get_owned_loan)],
) -> Loan:
    """Return a single loan after object-level ownership verification."""
    return loan


@router.post(
    "",
    response_model=LoanRead,
    status_code=status.HTTP_201_CREATED,
    summary="Выдача книги читателю (транзакция)",
    description=(
        "Атомарно блокирует строку книги (`SELECT FOR UPDATE`), проверяет наличие свободных "
        "экземпляров (`available_copies > 0`, иначе `409 Conflict`), уменьшает счётчик "
        "и создаёт запись в `loans`. Читатель может брать книги только на себя."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        403: {"model": ErrorResponse, "description": "Попытка оформить выдачу на другого читателя"},
        404: {"model": ErrorResponse, "description": "Книга или пользователь не найдены"},
        409: {"model": ErrorResponse, "description": "Нет доступных экземпляров книги"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации входных данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def issue_loan(
    payload: LoanCreate,
    loan_service: Annotated[LoanService, Depends(get_loan_service)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> Loan:
    """Issue a book loan inside an atomic database transaction."""
    return loan_service.issue_loan(payload, current_user=current_user)


@router.patch(
    "/{loan_id}",
    response_model=LoanRead,
    status_code=status.HTTP_200_OK,
    summary="Возврат книги по выдаче (транзакция + проверка владения)",
    description=(
        "Фиксирует возврат книги (`status = 'returned'`, `returned_at = NOW()`) "
        "и атомарно увеличивает `available_copies`. "
        "Читатель может вернуть только свою выдачу (чужая -> 404)."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        404: {"model": ErrorResponse, "description": "Выдача не найдена"},
        409: {"model": ErrorResponse, "description": "Выдача уже была возвращена"},
        422: {"model": ErrorResponse, "description": "Некорректный идентификатор"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def return_loan(
    loan: Annotated[Loan, Depends(get_owned_loan)],
    loan_service: Annotated[LoanService, Depends(get_loan_service)],
) -> Loan:
    """Close an active/overdue loan after ownership verification."""
    return loan_service.return_loan(loan.id)
