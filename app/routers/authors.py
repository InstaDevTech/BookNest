"""REST API router for the Authors resource (/api/v1/authors) backed by PostgreSQL."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.core.dependencies import (
    PaginationParams,
    get_author_service,
    get_book_service,
    parse_sort_param,
    require_role,
)
from app.models.author import Author
from app.models.user import User
from app.routers.books import BOOK_SORT_FIELDS
from app.schemas.author import AuthorCreate, AuthorRead, AuthorUpdate
from app.schemas.book import BookGenre, BookRead
from app.schemas.common import ErrorResponse, PaginatedResponse
from app.services.author_service import AuthorService
from app.services.book_service import BookService

router = APIRouter(prefix="/authors", tags=["Authors"])

AUTHOR_SORT_FIELDS = frozenset({"id", "full_name", "country", "birth_year", "created_at"})


@router.get(
    "",
    response_model=PaginatedResponse[AuthorRead],
    status_code=status.HTTP_200_OK,
    summary="Список авторов",
    description=(
        "Возвращает постраничный список авторов из PostgreSQL с фильтрацией по поисковой "
        "строке (`q`), стране (`country`) и многополевой сортировкой (`sort`)."
    ),
    responses={
        422: {
            "model": ErrorResponse,
            "description": "Некорректные параметры запроса или сортировки",
        },
    },
)
def list_authors(
    pagination: Annotated[PaginationParams, Depends()],
    author_service: Annotated[AuthorService, Depends(get_author_service)],
    q: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=100,
            description="Поиск по имени или биографии автора",
            examples=["Мартин"],
        ),
    ] = None,
    country: Annotated[
        str | None,
        Query(
            min_length=2,
            max_length=80,
            description="Фильтр по стране автора",
            examples=["США"],
        ),
    ] = None,
    sort: Annotated[
        str | None,
        Query(
            description=(
                "Сортировка по одному или нескольким полям через запятую "
                "(префикс '-' для убывания). Допустимые поля: "
                "id, full_name, country, birth_year, created_at."
            ),
            examples=["full_name,-birth_year"],
        ),
    ] = None,
) -> dict[str, Any]:
    """Return a paginated, filtered, and sorted list of authors."""
    sort_specs = parse_sort_param(sort, AUTHOR_SORT_FIELDS)
    items, total = author_service.list_authors(
        q=q,
        country=country,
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
    "/{author_id}",
    response_model=AuthorRead,
    status_code=status.HTTP_200_OK,
    summary="Детали автора по идентификатору",
    description="Возвращает публичный профиль автора. Если автор не найден — код 404.",
    responses={
        404: {"model": ErrorResponse, "description": "Автор не найден"},
        422: {"model": ErrorResponse, "description": "Некорректный идентификатор"},
    },
)
def get_author(
    author_id: Annotated[int, Path(ge=1, description="Идентификатор автора", examples=[1])],
    author_service: Annotated[AuthorService, Depends(get_author_service)],
) -> Author:
    """Return details of a single author."""
    return author_service.get_author(author_id)


@router.get(
    "/{author_id}/books",
    response_model=PaginatedResponse[BookRead],
    status_code=status.HTTP_200_OK,
    summary="Список книг указанного автора",
    description=(
        "Возвращает постраничный список книг конкретного автора с поддержкой "
        "фильтрации и сортировки. Если автор не найден — код 404."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "Автор не найден"},
        422: {"model": ErrorResponse, "description": "Некорректные параметры запроса"},
    },
)
def list_author_books(
    author_id: Annotated[int, Path(ge=1, description="Идентификатор автора", examples=[1])],
    pagination: Annotated[PaginationParams, Depends()],
    book_service: Annotated[BookService, Depends(get_book_service)],
    q: Annotated[
        str | None,
        Query(min_length=1, max_length=100, description="Поиск по названию, описанию или ISBN"),
    ] = None,
    genre: Annotated[BookGenre | None, Query(description="Фильтр по жанру")] = None,
    available_only: Annotated[
        bool,
        Query(description="Только книги со свободными экземплярами"),
    ] = False,
    sort: Annotated[
        str | None,
        Query(description="Сортировка книг (id, title, year, pages, available_copies, created_at)"),
    ] = None,
) -> dict[str, Any]:
    """Return paginated books written by the specified author."""
    sort_specs = parse_sort_param(sort, BOOK_SORT_FIELDS)
    items, total = book_service.list_books(
        author_id=author_id,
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


@router.post(
    "",
    response_model=AuthorRead,
    status_code=status.HTTP_201_CREATED,
    summary="Создание нового автора",
    description=(
        "Создаёт нового автора в каталоге. Возвращает 201 Created, "
        "409 Conflict при дублировании пары (full_name, birth_year) и 422 при ошибках валидации."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        403: {"model": ErrorResponse, "description": "Требуется роль librarian"},
        409: {"model": ErrorResponse, "description": "Автор уже существует"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def create_author(
    payload: AuthorCreate,
    author_service: Annotated[AuthorService, Depends(get_author_service)],
    _librarian: Annotated[User, Depends(require_role("librarian"))],
) -> Author:
    """Create a new author."""
    return author_service.create_author(payload)


@router.patch(
    "/{author_id}",
    response_model=AuthorRead,
    status_code=status.HTTP_200_OK,
    summary="Частичное обновление автора",
    description="Обновляет только переданные поля автора. Возвращает 404, 409 или 422 при ошибках.",
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        403: {"model": ErrorResponse, "description": "Требуется роль librarian"},
        404: {"model": ErrorResponse, "description": "Автор не найден"},
        409: {"model": ErrorResponse, "description": "Конфликт уникальности автора"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def update_author(
    author_id: Annotated[int, Path(ge=1, description="Идентификатор автора", examples=[1])],
    payload: AuthorUpdate,
    author_service: Annotated[AuthorService, Depends(get_author_service)],
    _librarian: Annotated[User, Depends(require_role("librarian"))],
) -> Author:
    """Partially update an existing author."""
    return author_service.update_author(author_id, payload)


@router.delete(
    "/{author_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Удаление автора",
    description=(
        "Удаляет автора и возвращает 204 No Content без тела. "
        "Если у автора есть связанные книги в каталоге — возвращает 409 Conflict."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Требуется аутентификация"},
        403: {"model": ErrorResponse, "description": "Требуется роль librarian"},
        404: {"model": ErrorResponse, "description": "Автор не найден"},
        409: {
            "model": ErrorResponse,
            "description": "Нельзя удалить автора, у которого есть книги",
        },
        422: {"model": ErrorResponse, "description": "Некорректный идентификатор"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def delete_author(
    author_id: Annotated[int, Path(ge=1, description="Идентификатор автора", examples=[1])],
    author_service: Annotated[AuthorService, Depends(get_author_service)],
    _librarian: Annotated[User, Depends(require_role("librarian"))],
) -> Response:
    """Delete an author if they have no associated books."""
    author_service.delete_author(author_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
