"""SQLAlchemy ORM model for the authors table."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.book import Book


class Author(Base):
    """Author entity (1:N with books)."""

    __tablename__ = "authors"
    __table_args__ = (
        UniqueConstraint("full_name", "birth_year", name="uq_authors_name_birth"),
        CheckConstraint("birth_year BETWEEN 1000 AND 2100", name="ck_authors_birth_year"),
        CheckConstraint(
            "death_year IS NULL OR death_year > birth_year",
            name="ck_authors_life_years",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    country: Mapped[str] = mapped_column(String(80), nullable=False)
    birth_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    death_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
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

    books: Mapped[list["Book"]] = relationship(
        back_populates="author",
        passive_deletes=True,
    )
