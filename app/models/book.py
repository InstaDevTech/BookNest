"""SQLAlchemy ORM model for the books table."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    desc,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.author import Author
    from app.models.genre import BookGenreLink
    from app.models.loan import Loan


class Book(Base):
    """Book entity (N:1 with authors, M:N with genres, 1:N with loans)."""

    __tablename__ = "books"
    __table_args__ = (
        UniqueConstraint("isbn", name="uq_books_isbn"),
        CheckConstraint("year BETWEEN 1450 AND 2100", name="ck_books_year"),
        CheckConstraint("pages BETWEEN 1 AND 10000", name="ck_books_pages"),
        CheckConstraint("total_copies BETWEEN 1 AND 500", name="ck_books_total_copies"),
        CheckConstraint(
            "available_copies >= 0 AND available_copies <= total_copies",
            name="ck_books_available_copies",
        ),
        Index("ix_books_author_year", "author_id", desc("year")),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    author_id: Mapped[int] = mapped_column(
        ForeignKey("authors.id", name="fk_books_author", ondelete="RESTRICT"),
        nullable=False,
    )
    isbn: Mapped[str] = mapped_column(String(20), nullable=False)
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    pages: Mapped[int] = mapped_column(Integer, nullable=False)
    total_copies: Mapped[int] = mapped_column(Integer, nullable=False)
    available_copies: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    author: Mapped["Author"] = relationship(back_populates="books")
    genre_links: Mapped[list["BookGenreLink"]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    loans: Mapped[list["Loan"]] = relationship(
        back_populates="book",
        passive_deletes=True,
    )

    @property
    def author_name(self) -> str:
        """Author full name derived from eager-loaded Author relationship."""
        return self.author.full_name if self.author is not None else "Неизвестный автор"

    @property
    def genre(self) -> str:
        """Primary genre slug derived from the M:N book_genres link (for API contract)."""
        for link in self.genre_links:
            if link.is_primary and link.genre is not None:
                return link.genre.slug
        if self.genre_links and self.genre_links[0].genre is not None:
            return self.genre_links[0].genre.slug
        return "programming"
