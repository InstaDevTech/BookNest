"""SQLAlchemy repository for the authors table (SQL queries only)."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.models.author import Author

AUTHOR_SORT_COLUMNS: dict[str, Any] = {
    "id": Author.id,
    "full_name": Author.full_name,
    "country": Author.country,
    "birth_year": Author.birth_year,
    "created_at": Author.created_at,
}


class AuthorRepository:
    """Data-access layer for Author ORM entities."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list(
        self,
        *,
        q: str | None = None,
        country: str | None = None,
        sort_specs: list[tuple[str, bool]] | None = None,
        offset: int = 0,
        limit: int = 10,
    ) -> tuple[list[Author], int]:
        """Return filtered, sorted, and paginated authors directly from PostgreSQL."""
        stmt = select(Author)
        count_stmt = select(func.count(Author.id))

        if q:
            pattern = f"%{q.strip()}%"
            cond = or_(Author.full_name.ilike(pattern), Author.bio.ilike(pattern))
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        if country:
            cond = func.lower(Author.country) == country.strip().lower()
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        order_clauses = []
        for field_name, descending in sort_specs or [("id", False)]:
            col = AUTHOR_SORT_COLUMNS[field_name]
            order_clauses.append(desc(col) if descending else asc(col))
        order_clauses.append(asc(Author.id))

        total = int(self._session.scalar(count_stmt) or 0)
        items = list(
            self._session.scalars(
                stmt.order_by(*order_clauses).offset(offset).limit(limit)
            ).all()
        )
        return items, total

    def get_by_id(self, author_id: int) -> Author | None:
        """Fetch an author by primary key or return None."""
        return self._session.get(Author, author_id)

    def exists(self, author_id: int) -> bool:
        """Return True if an author with the given ID exists."""
        stmt = select(Author.id).where(Author.id == author_id)
        return self._session.scalar(stmt) is not None

    def find_duplicate(
        self,
        full_name: str,
        birth_year: int,
        *,
        exclude_id: int | None = None,
    ) -> Author | None:
        """Find an existing author matching normalized (full_name, birth_year)."""
        normalized = " ".join(full_name.strip().lower().split())
        stmt = select(Author).where(
            func.lower(Author.full_name) == normalized,
            Author.birth_year == birth_year,
        )
        if exclude_id is not None:
            stmt = stmt.where(Author.id != exclude_id)
        return self._session.scalar(stmt)

    def add(self, author: Author) -> Author:
        """Stage a new Author entity and flush to obtain its generated ID."""
        self._session.add(author)
        self._session.flush()
        return author

    def touch_updated_at(self, author: Author) -> None:
        """Update updated_at timestamp and flush pending changes."""
        author.updated_at = datetime.now(UTC)
        self._session.flush()

    def delete(self, author: Author) -> None:
        """Stage author deletion and flush."""
        self._session.delete(author)
        self._session.flush()
