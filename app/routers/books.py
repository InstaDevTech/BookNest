"""REST API router for the Books resource (/api/v1/books) backed by PostgreSQL."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.core.dependencies import (
    PaginationParams,
    get_book_service,
    parse_sort_param,
    require_role,
)
from app.models.book import Book
from app.models.user import User
from app.schemas.book import BookCreate, BookGenre, BookRead, BookUpdate
from app.schemas.common import ErrorResponse, PaginatedResponse
from app.services.book_service import BookService

router = APIRouter(prefix="/books", tags=["Books"])

BOOK_SORT_FIELDS = frozenset({"id", "title", "year", "pages", "available_copies", "created_at"})


@router.get(
    "",
    response_model=PaginatedResponse[BookRead],
    status_code=status.HTTP_200_OK,
    summary="Список книг каталога",
    description=(
        "Возвращает постраничный список книг из PostgreSQL с фильтрацией (`q`, `genre`, "
        "`available_only`), многополевой сортировкой (`sort`, например `-year,title`) и пагинацией."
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
    book_service: Annotated[BookService, Depends(get_book_service)],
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
    items, total = book_service.list_books(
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
    book_service: Annotated[BookService, Depends(get_book_service)],
) -> Book:
    """Return details of a single book."""
    return book_service.get_book(book_id)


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
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        403: {"model": ErrorResponse, "description": "Требуется роль librarian"},
        404: {"model": ErrorResponse, "description": "Указанный автор не найден"},
        409: {"model": ErrorResponse, "description": "Книга с таким ISBN уже существует"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def create_book(
    payload: BookCreate,
    book_service: Annotated[BookService, Depends(get_book_service)],
    _librarian: Annotated[User, Depends(require_role("librarian"))],
) -> Book:
    """Create a new book."""
    return book_service.create_book(payload)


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
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        403: {"model": ErrorResponse, "description": "Требуется роль librarian"},
        404: {"model": ErrorResponse, "description": "Книга или указанный автор не найдены"},
        409: {"model": ErrorResponse, "description": "Конфликт уникальности ISBN"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def update_book(
    book_id: Annotated[int, Path(ge=1, description="Идентификатор книги", examples=[1])],
    payload: BookUpdate,
    book_service: Annotated[BookService, Depends(get_book_service)],
    _librarian: Annotated[User, Depends(require_role("librarian"))],
) -> Book:
    """Partially update an existing book."""
    return book_service.update_book(book_id, payload)


@router.delete(
    "/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Удаление книги",
    description="Удаляет книгу из каталога и возвращает пустой ответ с кодом 204 No Content.",
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        403: {"model": ErrorResponse, "description": "Требуется роль librarian"},
        404: {"model": ErrorResponse, "description": "Книга не найдена"},
        409: {"model": ErrorResponse, "description": "Нельзя удалить книгу с историей выдач"},
        422: {"model": ErrorResponse, "description": "Некорректный идентификатор"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def delete_book(
    book_id: Annotated[int, Path(ge=1, description="Идентификатор книги", examples=[1])],
    book_service: Annotated[BookService, Depends(get_book_service)],
    _librarian: Annotated[User, Depends(require_role("librarian"))],
) -> Response:
    """Delete a book and return an empty 204 response."""
    book_service.delete_book(book_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
