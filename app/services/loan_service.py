"""Domain service for transactional book loan issuance, return, and overdue reports."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.loan import Loan
from app.repositories.book_repository import BookRepository
from app.repositories.loan_repository import LoanRepository
from app.schemas.loan import LoanCreate

DEFAULT_LOAN_DAYS = 14


class LoanService:
    """Handles book lending inside explicit atomic database transactions."""

    def __init__(
        self,
        session: Session,
        loan_repo: LoanRepository,
        book_repo: BookRepository,
    ) -> None:
        self._session = session
        self._loan_repo = loan_repo
        self._book_repo = book_repo

    def list_loans(self, *, offset: int = 0, limit: int = 10) -> tuple[list[Loan], int]:
        return self._loan_repo.list(offset=offset, limit=limit)

    def list_overdue_loans(
        self,
        *,
        offset: int = 0,
        limit: int = 10,
    ) -> tuple[list[dict[str, Any]], int]:
        """Fetch overdue loan report rows from PostgreSQL VIEW v_overdue_loans."""
        return self._loan_repo.list_overdue_from_view(offset=offset, limit=limit)

    def issue_loan(self, payload: LoanCreate) -> Loan:
        """Issue a book in one atomic transaction with row lock (SELECT FOR UPDATE).

        Verifies that both user and book exist, checks ``available_copies > 0``
        (raising HTTP 409 Conflict otherwise), decrements ``available_copies``,
        and inserts the ``loans`` row atomically.
        """
        user = self._loan_repo.get_user_by_id(payload.user_id)
        if user is None:
            raise NotFoundError("Пользователь", payload.user_id)
        if not user.is_active:
            raise ConflictError(
                f"Пользователь с id={payload.user_id} неактивен и не может брать книги",
                field="user_id",
            )

        try:
            book = self._book_repo.get_by_id_for_update(payload.book_id)
            if book is None:
                raise NotFoundError("Книга", payload.book_id)
            if book.available_copies <= 0:
                raise ConflictError(
                    f"Нет свободных экземпляров книги «{book.title}» (available_copies = 0)",
                    field="book_id",
                )

            due_date = payload.due_date or (date.today() + timedelta(days=DEFAULT_LOAN_DAYS))
            loan = Loan(
                book_id=book.id,
                user_id=user.id,
                due_date=due_date,
                status="active",
            )
            book.available_copies -= 1
            self._book_repo.touch_updated_at(book)
            self._loan_repo.add(loan)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return loan

    def return_loan(self, loan_id: int) -> Loan:
        """Mark an active/overdue loan as returned and restore available_copies atomically."""
        try:
            loan = self._loan_repo.get_by_id_for_update(loan_id)
            if loan is None:
                raise NotFoundError("Выдача", loan_id)
            if loan.status == "returned" or loan.returned_at is not None:
                raise ConflictError(
                    f"Выдача с id={loan_id} уже была возвращена ранее",
                    field="loan_id",
                )

            book = self._book_repo.get_by_id_for_update(loan.book_id)
            if book is None:
                raise NotFoundError("Книга", loan.book_id)

            loan.status = "returned"
            loan.returned_at = datetime.now(UTC)
            if book.available_copies < book.total_copies:
                book.available_copies += 1
            self._book_repo.touch_updated_at(book)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return loan
