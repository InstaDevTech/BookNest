"""In-memory repository for Book records with ISBN uniqueness, filtering, and sorting."""

from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import ConflictError, DomainValidationError, NotFoundError
from app.schemas.book import BookCreate, BookGenre, BookUpdate


def _normalize_isbn(isbn: str) -> str:
    """Strip hyphens and spaces to compare ISBN values canonically."""
    return isbn.replace("-", "").replace(" ", "").upper()


def _apply_multi_sort(
    records: list[dict[str, Any]],
    sort_specs: list[tuple[str, bool]],
) -> list[dict[str, Any]]:
    """Apply stable multi-field sorting where each tuple is (field_name, descending)."""
    result = list(records)
    for field_name, descending in reversed(sort_specs):
        result.sort(
            key=lambda item: (
                item[field_name] is None,
                item[field_name].lower()
                if isinstance(item[field_name], str)
                else item[field_name],
            ),
            reverse=descending,
        )
    return result


class BookRepository:
    """In-memory storage for books; designed to be injected via FastAPI Depends."""

    def __init__(self, *, seed: bool = True) -> None:
        self._storage: dict[int, dict[str, Any]] = {}
        self._next_id: int = 1
        if seed:
            self._seed_initial_data()

    def _seed_initial_data(self) -> None:
        initial_books = [
            BookCreate(
                title="Чистый код: создание, анализ и рефакторинг",
                author_id=1,
                isbn="978-5-4461-0960-9",
                genre="programming",
                year=2019,
                pages=464,
                total_copies=5,
                available_copies=3,
                description=(
                    "Настольное руководство по написанию ясного, "
                    "расширяемого и тестируемого кода."
                ),
            ),
            BookCreate(
                title="Рефакторинг: улучшение проекта существующего кода",
                author_id=2,
                isbn="978-5-907144-46-0",
                genre="architecture",
                year=2020,
                pages=448,
                total_copies=4,
                available_copies=2,
                description=(
                    "Каталог проверенных приёмов пошаговой трансформации "
                    "унаследованного кода без изменения его внешнего поведения."
                ),
            ),
            BookCreate(
                title="Приёмы объектно-ориентированного проектирования. Паттерны проектирования",
                author_id=3,
                isbn="978-5-4461-1595-2",
                genre="architecture",
                year=2022,
                pages=368,
                total_copies=4,
                available_copies=4,
                description="Классический каталог 23 фундаментальных паттернов ООП.",
            ),
            BookCreate(
                title="Прагматичный программист: ваш путь к мастерству",
                author_id=4,
                isbn="978-5-907203-77-8",
                genre="methodology",
                year=2020,
                pages=368,
                total_copies=3,
                available_copies=1,
                description="Советы по инженерной культуре, гибкости и автоматизации рутины.",
            ),
            BookCreate(
                title="Предметно-ориентированное проектирование (DDD)",
                author_id=5,
                isbn="978-5-8459-1652-5",
                genre="architecture",
                year=2018,
                pages=448,
                total_copies=2,
                available_copies=0,
                description="Методология структуризации сложных программных систем (DDD).",
            ),
            BookCreate(
                title="Структура и интерпретация компьютерных программ (SICP)",
                author_id=6,
                isbn="978-5-907114-01-2",
                genre="computer-science",
                year=2021,
                pages=608,
                total_copies=2,
                available_copies=2,
                description="Легендарный вводный курс MIT по Computer Science.",
            ),
        ]
        for book in initial_books:
            self.create(book)

    def _check_isbn_unique(self, isbn: str, *, exclude_id: int | None = None) -> None:
        canonical = _normalize_isbn(isbn)
        for book_id, record in self._storage.items():
            if exclude_id is not None and book_id == exclude_id:
                continue
            if _normalize_isbn(record["isbn"]) == canonical:
                raise ConflictError(
                    f"Книга с ISBN «{isbn}» уже зарегистрирована в каталоге",
                    field="isbn",
                )

    def list(
        self,
        *,
        q: str | None = None,
        genre: BookGenre | None = None,
        available_only: bool = False,
        author_id: int | None = None,
        sort_specs: list[tuple[str, bool]] | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return filtered, sorted, and paginated books along with total count."""
        records = list(self._storage.values())

        if author_id is not None:
            records = [r for r in records if r["author_id"] == author_id]

        if genre is not None:
            records = [r for r in records if r["genre"] == genre]

        if available_only:
            records = [r for r in records if r["available_copies"] > 0]

        if q:
            needle = q.strip().lower()
            records = [
                r
                for r in records
                if needle in r["title"].lower()
                or needle in r["isbn"].lower()
                or (r["description"] is not None and needle in r["description"].lower())
            ]

        effective_sort = sort_specs or [("id", False)]
        records = _apply_multi_sort(records, effective_sort)

        total = len(records)
        return records[offset : offset + limit], total

    def get_by_id(self, book_id: int) -> dict[str, Any]:
        """Fetch a single book record or raise NotFoundError."""
        record = self._storage.get(book_id)
        if record is None:
            raise NotFoundError("Книга", book_id)
        return record

    def has_books_by_author(self, author_id: int) -> bool:
        """Return True if at least one book references the given author."""
        return any(r["author_id"] == author_id for r in self._storage.values())

    def create(self, payload: BookCreate) -> dict[str, Any]:
        """Insert a new book record after checking ISBN uniqueness."""
        self._check_isbn_unique(payload.isbn)
        now = datetime.now(UTC)
        book_id = self._next_id
        self._next_id += 1

        record: dict[str, Any] = {
            "id": book_id,
            **payload.model_dump(),
            "created_at": now,
            "updated_at": now,
            # Internal service field intentionally hidden by BookRead response_model
            "internal_shelf_note": f"audit-shelf-A{book_id:02d}",
        }
        self._storage[book_id] = record
        return record

    def update(self, book_id: int, payload: BookUpdate) -> dict[str, Any]:
        """Partially update an existing book record."""
        record = self.get_by_id(book_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return record

        if "isbn" in updates and updates["isbn"] is not None:
            self._check_isbn_unique(updates["isbn"], exclude_id=book_id)

        new_total = updates.get("total_copies", record["total_copies"])
        new_available = updates.get("available_copies", record["available_copies"])
        if new_available > new_total:
            raise DomainValidationError(
                "Количество доступных экземпляров (available_copies) "
                "не может превышать общее количество (total_copies)",
                field="available_copies",
            )

        record.update(updates)
        record["updated_at"] = datetime.now(UTC)
        return record

    def delete(self, book_id: int) -> None:
        """Delete a book record or raise NotFoundError."""
        if book_id not in self._storage:
            raise NotFoundError("Книга", book_id)
        del self._storage[book_id]
