"""Domain service for Author operations (business rules & transaction boundaries)."""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, DomainValidationError, NotFoundError
from app.models.author import Author
from app.repositories.author_repository import AuthorRepository
from app.repositories.book_repository import BookRepository
from app.schemas.author import AuthorCreate, AuthorUpdate


class AuthorService:
    """Orchestrates author business rules and coordinates repositories."""

    def __init__(
        self,
        session: Session,
        author_repo: AuthorRepository,
        book_repo: BookRepository,
    ) -> None:
        self._session = session
        self._author_repo = author_repo
        self._book_repo = book_repo

    def list_authors(
        self,
        *,
        q: str | None = None,
        country: str | None = None,
        sort_specs: list[tuple[str, bool]] | None = None,
        offset: int = 0,
        limit: int = 10,
    ) -> tuple[list[Author], int]:
        return self._author_repo.list(
            q=q,
            country=country,
            sort_specs=sort_specs,
            offset=offset,
            limit=limit,
        )

    def get_author(self, author_id: int) -> Author:
        author = self._author_repo.get_by_id(author_id)
        if author is None:
            raise NotFoundError("Автор", author_id)
        return author

    def create_author(self, payload: AuthorCreate) -> Author:
        if self._author_repo.find_duplicate(payload.full_name, payload.birth_year) is not None:
            raise ConflictError(
                f"Автор «{payload.full_name}» ({payload.birth_year} г.р.) "
                "уже существует в каталоге",
                field="full_name",
            )
        author = Author(**payload.model_dump())
        try:
            self._author_repo.add(author)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return author

    def update_author(self, author_id: int, payload: AuthorUpdate) -> Author:
        author = self.get_author(author_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return author

        new_full_name = updates.get("full_name", author.full_name)
        new_birth_year = updates.get("birth_year", author.birth_year)
        new_death_year = updates.get("death_year", author.death_year)

        if new_death_year is not None and new_death_year <= new_birth_year:
            raise DomainValidationError(
                "Год смерти должен быть больше года рождения",
                field="death_year",
            )

        if (
            self._author_repo.find_duplicate(new_full_name, new_birth_year, exclude_id=author_id)
            is not None
        ):
            raise ConflictError(
                f"Автор «{new_full_name}» ({new_birth_year} г.р.) уже существует в каталоге",
                field="full_name",
            )

        for field_name, value in updates.items():
            setattr(author, field_name, value)
        try:
            self._author_repo.touch_updated_at(author)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return author

    def delete_author(self, author_id: int) -> None:
        author = self.get_author(author_id)
        if self._book_repo.has_books_by_author(author_id):
            raise ConflictError(
                f"Невозможно удалить автора с id={author_id}, пока в каталоге есть его книги",
                field="author_id",
            )
        try:
            self._author_repo.delete(author)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
