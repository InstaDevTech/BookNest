"""REST API router for transactional book loans and the v_overdue_loans VIEW report."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, status

from app.core.dependencies import PaginationParams, get_loan_service
from app.models.loan import Loan
from app.schemas.common import ErrorResponse, PaginatedResponse
from app.schemas.loan import LoanCreate, LoanRead, OverdueLoanRead
from app.services.loan_service import LoanService

router = APIRouter(prefix="/loans", tags=["Loans"])


@router.get(
    "",
    response_model=PaginatedResponse[LoanRead],
    status_code=status.HTTP_200_OK,
    summary="Список выдач книг",
    description="Возвращает постраничный список всех выдач (новые сверху).",
)
def list_loans(
    pagination: Annotated[PaginationParams, Depends()],
    loan_service: Annotated[LoanService, Depends(get_loan_service)],
) -> dict[str, Any]:
    """Return paginated loan records."""
    items, total = loan_service.list_loans(offset=pagination.offset, limit=pagination.limit)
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
    summary="Отчёт по просроченным выдачам (PostgreSQL VIEW v_overdue_loans)",
    description=(
        "Читает просроченные выдачи из SQL-представления `v_overdue_loans` "
        "(созданного второй миграцией Alembic) с количеством дней просрочки и контактами читателя."
    ),
)
def list_overdue_loans(
    pagination: Annotated[PaginationParams, Depends()],
    loan_service: Annotated[LoanService, Depends(get_loan_service)],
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


@router.post(
    "",
    response_model=LoanRead,
    status_code=status.HTTP_201_CREATED,
    summary="Выдача книги читателю (транзакция)",
    description=(
        "Атомарно блокирует строку книги (`SELECT FOR UPDATE`), проверяет наличие свободных "
        "экземпляров (`available_copies > 0`, иначе `409 Conflict`), уменьшает счётчик "
        "и создаёт запись в таблице `loans`."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Книга или пользователь не найдены"},
        409: {"model": ErrorResponse, "description": "Нет доступных экземпляров книги"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации входных данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def issue_loan(
    payload: LoanCreate,
    loan_service: Annotated[LoanService, Depends(get_loan_service)],
) -> Loan:
    """Issue a book loan inside an atomic database transaction."""
    return loan_service.issue_loan(payload)


@router.patch(
    "/{loan_id}",
    response_model=LoanRead,
    status_code=status.HTTP_200_OK,
    summary="Возврат книги по выдаче (транзакция)",
    description=(
        "Фиксирует возврат книги (`status = 'returned'`, `returned_at = NOW()`) "
        "и атомарно увеличивает `available_copies` книги."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Выдача не найдена"},
        409: {"model": ErrorResponse, "description": "Выдача уже была возвращена"},
        422: {"model": ErrorResponse, "description": "Некорректный идентификатор"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def return_loan(
    loan_id: Annotated[int, Path(ge=1, description="Идентификатор выдачи", examples=[1])],
    loan_service: Annotated[LoanService, Depends(get_loan_service)],
) -> Loan:
    """Close an active/overdue loan and restore book availability."""
    return loan_service.return_loan(loan_id)
