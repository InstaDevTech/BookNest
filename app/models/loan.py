"""SQLAlchemy ORM model for the loans table."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.book import Book
    from app.models.user import User


class Loan(Base):
    """Book loan record (1:N from books and 1:N from users)."""

    __tablename__ = "loans"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'returned', 'overdue')", name="ck_loans_status"),
        CheckConstraint("due_date >= borrowed_at::date", name="ck_loans_due_after_borrow"),
        CheckConstraint(
            "(status = 'returned' AND returned_at IS NOT NULL) "
            "OR (status <> 'returned' AND returned_at IS NULL)",
            name="ck_loans_returned_consistency",
        ),
        Index(
            "ix_loans_active_due_date",
            "due_date",
            postgresql_where=text("returned_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.id", name="fk_loans_book", ondelete="RESTRICT"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", name="fk_loans_user", ondelete="RESTRICT"),
        nullable=False,
    )
    borrowed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="active")

    book: Mapped["Book"] = relationship(back_populates="loans")
    user: Mapped["User"] = relationship(back_populates="loans")

    @property
    def book_title(self) -> str:
        """Book title derived from eager-loaded Book relationship."""
        return self.book.title if self.book is not None else f"Книга #{self.book_id}"
