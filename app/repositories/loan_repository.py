"""SQLAlchemy repository for loans, users, and the v_overdue_loans SQL VIEW."""

from __future__ import annotations

from typing import Any

from sqlalchemy import asc, desc, func, select, text
from sqlalchemy.orm import Session, selectinload

from app.models.loan import Loan
from app.models.user import User


class LoanRepository:
    """Data-access layer for Loan and User entities plus v_overdue_loans VIEW."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list(
        self,
        *,
        user_id: int | None = None,
        offset: int = 0,
        limit: int = 10,
    ) -> tuple[list[Loan], int]:
        """Return paginated loans ordered newest-first (optionally filtered by user_id)."""
        count_stmt = select(func.count(Loan.id))
        stmt = select(Loan).options(selectinload(Loan.book), selectinload(Loan.user))
        if user_id is not None:
            count_stmt = count_stmt.where(Loan.user_id == user_id)
            stmt = stmt.where(Loan.user_id == user_id)
        total = int(self._session.scalar(count_stmt) or 0)
        stmt = stmt.order_by(desc(Loan.borrowed_at), desc(Loan.id)).offset(offset).limit(limit)
        return list(self._session.scalars(stmt).all()), total

    def list_overdue_from_view(
        self,
        *,
        offset: int = 0,
        limit: int = 10,
    ) -> tuple[list[dict[str, Any]], int]:
        """Query overdue loans directly from the PostgreSQL v_overdue_loans VIEW."""
        total = int(self._session.scalar(text("SELECT COUNT(*) FROM v_overdue_loans")) or 0)
        rows = (
            self._session.execute(
                text(
                    """
                    SELECT
                        loan_id,
                        book_id,
                        book_title,
                        book_isbn,
                        user_id,
                        reader_name,
                        reader_email,
                        student_card_no,
                        borrowed_at,
                        due_date,
                        days_overdue
                    FROM v_overdue_loans
                    ORDER BY days_overdue DESC, loan_id ASC
                    LIMIT :limit OFFSET :offset
                    """
                ),
                {"limit": limit, "offset": offset},
            )
            .mappings()
            .all()
        )
        return [dict(row) for row in rows], total

    def get_by_id(self, loan_id: int) -> Loan | None:
        """Fetch a loan by primary key with eager-loaded book and user."""
        stmt = (
            select(Loan)
            .options(selectinload(Loan.book), selectinload(Loan.user))
            .where(Loan.id == loan_id)
        )
        return self._session.scalar(stmt)

    def get_by_id_for_update(self, loan_id: int) -> Loan | None:
        """Fetch and row-lock a loan row inside a transaction."""
        stmt = (
            select(Loan)
            .options(selectinload(Loan.book), selectinload(Loan.user))
            .where(Loan.id == loan_id)
            .with_for_update()
        )
        return self._session.scalar(stmt)

    def get_user_by_id(self, user_id: int) -> User | None:
        """Fetch a user by primary key."""
        stmt = select(User).options(selectinload(User.profile)).where(User.id == user_id)
        return self._session.scalar(stmt)

    def has_loans_for_book(self, book_id: int) -> bool:
        """Return True if any loan record references book_id."""
        stmt = select(Loan.id).where(Loan.book_id == book_id).order_by(asc(Loan.id)).limit(1)
        return self._session.scalar(stmt) is not None

    def add(self, loan: Loan) -> Loan:
        """Stage a new Loan entity, flush, and return it with eager-loaded book."""
        self._session.add(loan)
        self._session.flush()
        return self.get_by_id(loan.id) or loan
