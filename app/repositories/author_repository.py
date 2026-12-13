"""In-memory repository for Author records with ID generation and filtering."""

from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import ConflictError, DomainValidationError, NotFoundError
from app.schemas.author import AuthorCreate, AuthorUpdate


def _normalize_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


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


class AuthorRepository:
    """In-memory storage for authors; designed to be injected via FastAPI Depends."""

    def __init__(self, *, seed: bool = True) -> None:
        self._storage: dict[int, dict[str, Any]] = {}
        self._next_id: int = 1
        if seed:
            self._seed_initial_data()

    def _seed_initial_data(self) -> None:
        initial_authors = [
            AuthorCreate(
                full_name="Роберт К. Мартин",
                country="США",
                birth_year=1952,
                bio="Инженер-программист, соавтор Agile Manifesto и автор серии «Чистый код».",
            ),
            AuthorCreate(
                full_name="Мартин Фаулер",
                country="Великобритания",
                birth_year=1963,
                bio="Специалист по архитектуре ПО, автор книги «Рефакторинг».",
            ),
            AuthorCreate(
                full_name="Эрих Гамма",
                country="Швейцария",
                birth_year=1961,
                bio="Соавтор книги «Паттерны проектирования» (Gang of Four) и создатель JUnit.",
            ),
            AuthorCreate(
                full_name="Эндрю Хант",
                country="США",
                birth_year=1964,
                bio="Соавтор книги «Прагматичный программист» и основатель Pragmatic Bookshelf.",
            ),
            AuthorCreate(
                full_name="Эрик Эванс",
                country="США",
                birth_year=1962,
                bio="Автор концепции предметно-ориентированного проектирования (DDD).",
            ),
            AuthorCreate(
                full_name="Харольд Абельсон",
                country="США",
                birth_year=1947,
                bio="Профессор MIT и соавтор классического учебника SICP.",
            ),
        ]
        for author in initial_authors:
            self.create(author)

    def _check_duplicate(
        self,
        full_name: str,
        birth_year: int,
        *,
        exclude_id: int | None = None,
    ) -> None:
        target = (_normalize_name(full_name), birth_year)
        for author_id, record in self._storage.items():
            if exclude_id is not None and author_id == exclude_id:
                continue
            if (_normalize_name(record["full_name"]), record["birth_year"]) == target:
                raise ConflictError(
                    f"Автор «{full_name}» ({birth_year} г.р.) уже существует в каталоге",
                    field="full_name",
                )

    def list(
        self,
        *,
        q: str | None = None,
        country: str | None = None,
        sort_specs: list[tuple[str, bool]] | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return filtered, sorted, and paginated authors along with total count."""
        records = list(self._storage.values())

        if q:
            needle = q.strip().lower()
            records = [
                r
                for r in records
                if needle in r["full_name"].lower()
                or (r["bio"] is not None and needle in r["bio"].lower())
            ]

        if country:
            country_needle = country.strip().lower()
            records = [r for r in records if r["country"].lower() == country_needle]

        effective_sort = sort_specs or [("id", False)]
        records = _apply_multi_sort(records, effective_sort)

        total = len(records)
        return records[offset : offset + limit], total

    def get_by_id(self, author_id: int) -> dict[str, Any]:
        """Fetch a single author record or raise NotFoundError."""
        record = self._storage.get(author_id)
        if record is None:
            raise NotFoundError("Автор", author_id)
        return record

    def exists(self, author_id: int) -> bool:
        """Check whether an author with the given ID exists."""
        return author_id in self._storage

    def create(self, payload: AuthorCreate) -> dict[str, Any]:
        """Insert a new author record and return it."""
        self._check_duplicate(payload.full_name, payload.birth_year)
        now = datetime.now(UTC)
        author_id = self._next_id
        self._next_id += 1

        record: dict[str, Any] = {
            "id": author_id,
            **payload.model_dump(),
            "created_at": now,
            "updated_at": now,
            # Internal service field intentionally hidden by AuthorRead response_model
            "internal_audit_tag": f"author-storage-{author_id}",
        }
        self._storage[author_id] = record
        return record

    def update(self, author_id: int, payload: AuthorUpdate) -> dict[str, Any]:
        """Partially update an existing author record."""
        record = self.get_by_id(author_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return record

        new_full_name = updates.get("full_name", record["full_name"])
        new_birth_year = updates.get("birth_year", record["birth_year"])
        new_death_year = updates.get("death_year", record["death_year"])

        if new_death_year is not None and new_death_year <= new_birth_year:
            raise DomainValidationError(
                "Год смерти должен быть больше года рождения",
                field="death_year",
            )

        self._check_duplicate(new_full_name, new_birth_year, exclude_id=author_id)

        record.update(updates)
        record["updated_at"] = datetime.now(UTC)
        return record

    def delete(self, author_id: int) -> None:
        """Delete an author record or raise NotFoundError."""
        if author_id not in self._storage:
            raise NotFoundError("Автор", author_id)
        del self._storage[author_id]
