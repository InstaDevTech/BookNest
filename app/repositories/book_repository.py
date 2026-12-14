"""SQLAlchemy repository for books and genres (DB-side filtering, sorting, selectinload)."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.book import Book
from app.models.genre import BookGenreLink, Genre

BOOK_SORT_COLUMNS: dict[str, Any] = {
    "id": Book.id,
    "title": Book.title,
    "year": Book.year,
    "pages": Book.pages,
    "available_copies": Book.available_copies,
    "created_at": Book.created_at,
}

GENRE_TITLES: dict[str, str] = {
    "programming": "Программирование",
    "architecture": "Архитектура ПО",
    "computer-science": "Computer Science",
    "methodology": "Методология и процесс",
    "fiction": "Художественная литература",
    "science": "Наука и математика",
}


def _normalize_isbn_sql() -> Any:
    """Canonical SQL expression removing hyphens and spaces from books.isbn."""
    return func.upper(func.replace(func.replace(Book.isbn, "-", ""), " ", ""))


class BookRepository:
    """Data-access layer for Book and Genre ORM entities."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def _eager_options(self) -> tuple[Any, ...]:
        """Eager-load M:N genres and author in constant queries (eliminates N+1)."""
        return (
            selectinload(Book.genre_links).selectinload(BookGenreLink.genre),
            selectinload(Book.author),
        )

    def list(
        self,
        *,
        q: str | None = None,
        genre: str | None = None,
        available_only: bool = False,
        author_id: int | None = None,
        sort_specs: list[tuple[str, bool]] | None = None,
        offset: int = 0,
        limit: int = 10,
    ) -> tuple[list[Book], int]:
        """Return filtered, sorted, and paginated books with eager-loaded relations."""
        stmt = select(Book).options(*self._eager_options())
        count_stmt = select(func.count(Book.id))

        if author_id is not None:
            stmt = stmt.where(Book.author_id == author_id)
            count_stmt = count_stmt.where(Book.author_id == author_id)

        if genre is not None:
            genre_cond = Book.genre_links.any(BookGenreLink.genre.has(Genre.slug == genre))
            stmt = stmt.where(genre_cond)
            count_stmt = count_stmt.where(genre_cond)

        if available_only:
            stmt = stmt.where(Book.available_copies > 0)
            count_stmt = count_stmt.where(Book.available_copies > 0)

        if q:
            pattern = f"%{q.strip()}%"
            q_cond = or_(
                Book.title.ilike(pattern),
                Book.isbn.ilike(pattern),
                Book.description.ilike(pattern),
            )
            stmt = stmt.where(q_cond)
            count_stmt = count_stmt.where(q_cond)

        order_clauses = []
        for field_name, descending in sort_specs or [("id", False)]:
            col = BOOK_SORT_COLUMNS[field_name]
            order_clauses.append(desc(col) if descending else asc(col))
        order_clauses.append(asc(Book.id))

        total = int(self._session.scalar(count_stmt) or 0)
        items = list(
            self._session.scalars(
                stmt.order_by(*order_clauses).offset(offset).limit(limit)
            ).all()
        )
        return items, total

    def get_by_id(self, book_id: int) -> Book | None:
        """Fetch a single book with eager-loaded genres and author."""
        stmt = select(Book).options(*self._eager_options()).where(Book.id == book_id)
        return self._session.scalar(stmt)

    def get_by_id_for_update(self, book_id: int) -> Book | None:
        """Fetch and row-lock a book row (SELECT ... FOR UPDATE) inside a transaction."""
        stmt = select(Book).where(Book.id == book_id).with_for_update()
        return self._session.scalar(stmt)

    def find_by_canonical_isbn(
        self,
        isbn: str,
        *,
        exclude_id: int | None = None,
    ) -> Book | None:
        """Find a book with the same canonical ISBN (ignoring hyphens and spaces)."""
        canonical = isbn.replace("-", "").replace(" ", "").upper()
        stmt = select(Book).where(_normalize_isbn_sql() == canonical)
        if exclude_id is not None:
            stmt = stmt.where(Book.id != exclude_id)
        return self._session.scalar(stmt)

    def has_books_by_author(self, author_id: int) -> bool:
        """Return True if at least one book references author_id."""
        stmt = select(Book.id).where(Book.author_id == author_id).limit(1)
        return self._session.scalar(stmt) is not None

    def get_or_create_genre(self, slug: str) -> Genre:
        """Fetch a Genre by slug or insert it if missing."""
        genre = self._session.scalar(select(Genre).where(Genre.slug == slug))
        if genre is None:
            genre = Genre(slug=slug, name=GENRE_TITLES.get(slug, slug))
            self._session.add(genre)
            self._session.flush()
        return genre

    def add(self, book: Book, *, primary_genre: Genre) -> Book:
        """Insert a new Book and link its primary Genre in book_genres."""
        self._session.add(book)
        self._session.flush()
        link = BookGenreLink(book_id=book.id, genre_id=primary_genre.id, is_primary=True)
        self._session.add(link)
        self._session.flush()
        self._session.expire(book, ["genre_links"])
        return self.get_by_id(book.id) or book

    def set_primary_genre(self, book: Book, genre: Genre) -> None:
        """Replace or mark the book's primary genre in book_genres."""
        existing_link: BookGenreLink | None = None
        for link in book.genre_links:
            if link.genre_id == genre.id:
                link.is_primary = True
                existing_link = link
            else:
                link.is_primary = False
        if existing_link is None:
            self._session.add(BookGenreLink(book_id=book.id, genre_id=genre.id, is_primary=True))
        self._session.flush()

    def touch_updated_at(self, book: Book) -> None:
        """Update updated_at timestamp and flush pending changes."""
        book.updated_at = datetime.now(UTC)
        self._session.flush()

    def delete(self, book: Book) -> None:
        """Stage book deletion and flush."""
        self._session.delete(book)
        self._session.flush()
