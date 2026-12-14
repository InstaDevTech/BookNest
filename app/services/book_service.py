"""Domain service for Book operations (business rules & transaction boundaries)."""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, DomainValidationError, NotFoundError
from app.models.book import Book
from app.repositories.author_repository import AuthorRepository
from app.repositories.book_repository import BookRepository
from app.repositories.loan_repository import LoanRepository
from app.schemas.book import BookCreate, BookGenre, BookUpdate


class BookService:
    """Orchestrates book business rules while keeping SQL inside repositories."""

    def __init__(
        self,
        session: Session,
        book_repo: BookRepository,
        author_repo: AuthorRepository,
        loan_repo: LoanRepository,
    ) -> None:
        self._session = session
        self._book_repo = book_repo
        self._author_repo = author_repo
        self._loan_repo = loan_repo

    def list_books(
        self,
        *,
        q: str | None = None,
        genre: BookGenre | None = None,
        available_only: bool = False,
        author_id: int | None = None,
        sort_specs: list[tuple[str, bool]] | None = None,
        offset: int = 0,
        limit: int = 10,
    ) -> tuple[list[Book], int]:
        if author_id is not None and not self._author_repo.exists(author_id):
            raise NotFoundError("Автор", author_id)
        return self._book_repo.list(
            q=q,
            genre=genre,
            available_only=available_only,
            author_id=author_id,
            sort_specs=sort_specs,
            offset=offset,
            limit=limit,
        )

    def get_book(self, book_id: int) -> Book:
        book = self._book_repo.get_by_id(book_id)
        if book is None:
            raise NotFoundError("Книга", book_id)
        return book

    def create_book(self, payload: BookCreate) -> Book:
        if not self._author_repo.exists(payload.author_id):
            raise NotFoundError("Автор", payload.author_id)
        if self._book_repo.find_by_canonical_isbn(payload.isbn) is not None:
            raise ConflictError(
                f"Книга с ISBN «{payload.isbn}» уже зарегистрирована в каталоге",
                field="isbn",
            )

        data = payload.model_dump(exclude={"genre"})
        book = Book(**data)
        try:
            genre = self._book_repo.get_or_create_genre(payload.genre)
            created = self._book_repo.add(book, primary_genre=genre)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return created

    def update_book(self, book_id: int, payload: BookUpdate) -> Book:
        book = self.get_book(book_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return book

        if "author_id" in updates and not self._author_repo.exists(updates["author_id"]):
            raise NotFoundError("Автор", updates["author_id"])

        if "isbn" in updates and (
            self._book_repo.find_by_canonical_isbn(updates["isbn"], exclude_id=book_id) is not None
        ):
            raise ConflictError(
                f"Книга с ISBN «{updates['isbn']}» уже зарегистрирована в каталоге",
                field="isbn",
            )

        new_total = updates.get("total_copies", book.total_copies)
        new_available = updates.get("available_copies", book.available_copies)
        if new_available > new_total:
            raise DomainValidationError(
                "Количество доступных экземпляров (available_copies) "
                "не может превышать общее количество (total_copies)",
                field="available_copies",
            )

        genre_slug: str | None = updates.pop("genre", None)
        for field_name, value in updates.items():
            setattr(book, field_name, value)

        try:
            if genre_slug is not None:
                genre = self._book_repo.get_or_create_genre(genre_slug)
                self._book_repo.set_primary_genre(book, genre)
            self._book_repo.touch_updated_at(book)
            self._session.commit()
            refreshed = self._book_repo.get_by_id(book_id)
        except Exception:
            self._session.rollback()
            raise
        return refreshed or book

    def delete_book(self, book_id: int) -> None:
        book = self.get_book(book_id)
        if self._loan_repo.has_loans_for_book(book_id):
            raise ConflictError(
                f"Невозможно удалить книгу с id={book_id}, пока по ней есть история выдач",
                field="book_id",
            )
        try:
            self._book_repo.delete(book)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
