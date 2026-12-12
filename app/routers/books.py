"""REST API router for the Books resource (/api/v1/books)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.core.dependencies import (
    PaginationParams,
    get_author_repository,
    get_book_repository,
    parse_sort_param,
)
from app.core.exceptions import NotFoundError
from app.repositories.author_repository import AuthorRepository
from app.repositories.book_repository import BookRepository
from app.schemas.book import BookCreate, BookGenre, BookRead, BookUpdate
from app.schemas.common import ErrorResponse, PaginatedResponse

router = APIRouter(prefix="/books", tags=["Books"])

BOOK_SORT_FIELDS = frozenset({"id", "title", "year", "pages", "available_copies", "created_at"})


@router.get(
    "",
    response_model=PaginatedResponse[BookRead],
    status_code=status.HTTP_200_OK,
    summary="Список книг каталога",
    description=(
        "Возвращает постраничный список книг с поддержкой полнотекстового поиска (`q`), "
        "фильтрации по жанру (`genre`) и наличию свободных экземпляров (`available_only`), "
        "а также многополевой сортировки (`sort`, например `-year,title`)."
    ),
    responses={
        422: {
            "model": ErrorResponse,
            "description": "Некорректные параметры запроса или сортировки",
        },
    },
)
def list_books(
    pagination: Annotated[PaginationParams, Depends()],
    book_repo: Annotated[BookRepository, Depends(get_book_repository)],
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=100,
            description="Поиск по названию, описанию или ISBN",
            examples=["Чистый код"],
        ),
    ] = None,
    genre: Annotated[
        BookGenre | None,
        Query(description="Фильтр по жанру книги", examples=["programming"]),
    ] = None,
    available_only: Annotated[
        bool,
        Query(description="Показать только книги со свободными экземплярами (> 0)"),
    ] = False,
    sort: Annotated[
        str | None,
        Query(
            description=(
                "Сортировка по одному или нескольким полям через запятую "
                "(префикс '-' для убывания). Допустимые поля: "
                "id, title, year, pages, available_copies, created_at."
            ),
            examples=["-year,title"],
        ),
    ] = None,
) -> dict[str, Any]:
    """Return a paginated, filtered, and sorted list of books."""
    sort_specs = parse_sort_param(sort, BOOK_SORT_FIELDS)
    items, total = book_repo.list(
        q=q,
        genre=genre,
        available_only=available_only,
        sort_specs=sort_specs,
        offset=pagination.offset,
        limit=pagination.limit,
    )
    return {
        "items": items,
        "total": total,
        "page": pagination.page,
        "size": pagination.size,
    }


@router.get(
    "/{book_id}",
    response_model=BookRead,
    status_code=status.HTTP_200_OK,
    summary="Детали книги по идентификатору",
    description="Возвращает полную публичную карточку книги. Если книга не найдена — код 404.",
    responses={
        404: {"model": ErrorResponse, "description": "Книга не найдена"},
        422: {"model": ErrorResponse, "description": "Некорректный идентификатор"},
    },
)
def get_book(
    book_id: Annotated[int, Path(ge=1, description="Идентификатор книги", examples=[1])],
    book_repo: Annotated[BookRepository, Depends(get_book_repository)],
) -> dict[str, Any]:
    """Return details of a single book."""
    return book_repo.get_by_id(book_id)


@router.post(
    "",
    response_model=BookRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создание новой книги",
    description=(
        "Добавляет новую книгу в каталог. Проверяет существование автора (`author_id`), "
        "уникальность ISBN (409 при дублировании) и ограничения Pydantic (422)."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Указанный автор не найден"},
        409: {"model": ErrorResponse, "description": "Книга с таким ISBN уже существует"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def create_book(
    payload: BookCreate,
    book_repo: Annotated[BookRepository, Depends(get_book_repository)],
    author_repo: Annotated[AuthorRepository, Depends(get_author_repository)],
) -> dict[str, Any]:
    """Create a new book after verifying the referenced author exists."""
    if not author_repo.exists(payload.author_id):
        raise NotFoundError("Автор", payload.author_id)
    return book_repo.create(payload)


@router.patch(
    "/{book_id}",
    response_model=BookRead,
    status_code=status.HTTP_200_OK,
    summary="Частичное обновление книги",
    description=(
        "Обновляет только поля, явно переданные в теле запроса. "
        "Проверяет существование книги (404), нового автора (404), "
        "уникальность ISBN (409) и согласованность экземпляров (422)."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Книга или указанный автор не найдены"},
        409: {"model": ErrorResponse, "description": "Конфликт уникальности ISBN"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def update_book(
    book_id: Annotated[int, Path(ge=1, description="Идентификатор книги", examples=[1])],
    payload: BookUpdate,
    book_repo: Annotated[BookRepository, Depends(get_book_repository)],
    author_repo: Annotated[AuthorRepository, Depends(get_author_repository)],
) -> dict[str, Any]:
    """Partially update an existing book."""
    if payload.author_id is not None and not author_repo.exists(payload.author_id):
        raise NotFoundError("Автор", payload.author_id)
    return book_repo.update(book_id, payload)


@router.delete(
    "/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Удаление книги",
    description="Удаляет книгу из каталога и возвращает пустой ответ с кодом 204 No Content.",
    responses={
        404: {"model": ErrorResponse, "description": "Книга не найдена"},
        422: {"model": ErrorResponse, "description": "Некорректный идентификатор"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def delete_book(
    book_id: Annotated[int, Path(ge=1, description="Идентификатор книги", examples=[1])],
    book_repo: Annotated[BookRepository, Depends(get_book_repository)],
) -> Response:
    """Delete a book and return an empty 204 response."""
    book_repo.delete(book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
