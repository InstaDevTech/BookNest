"""SQLAlchemy ORM models for genres and book_genres (M:N join table)."""

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.book import Book


class Genre(Base):
    """Normalized book genre lookup table (3NF)."""

    __tablename__ = "genres"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_genres_slug"),
        UniqueConstraint("name", name="uq_genres_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    book_links: Mapped[list["BookGenreLink"]] = relationship(
        back_populates="genre",
        passive_deletes=True,
    )


class BookGenreLink(Base):
    """M:N association table between books and genres with composite primary key."""

    __tablename__ = "book_genres"

    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.id", name="fk_book_genres_book", ondelete="CASCADE"),
        primary_key=True,
    )
    genre_id: Mapped[int] = mapped_column(
        ForeignKey("genres.id", name="fk_book_genres_genre", ondelete="RESTRICT"),
        primary_key=True,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    book: Mapped["Book"] = relationship(back_populates="genre_links")
    genre: Mapped["Genre"] = relationship(back_populates="book_links")
