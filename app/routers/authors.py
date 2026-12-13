"""REST API router for the Authors resource (/api/v1/authors)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Response, status

from app.core.dependencies import (
    PaginationParams,
    get_author_repository,
    get_book_repository,
    parse_sort_param,
)
from app.core.exceptions import ConflictError
from app.repositories.author_repository import AuthorRepository
from app.repositories.book_repository import BookRepository
from app.routers.books import BOOK_SORT_FIELDS
from app.schemas.author import AuthorCreate, AuthorRead, AuthorUpdate
from app.schemas.book import BookGenre, BookRead
from app.schemas.common import ErrorResponse, PaginatedResponse

router = APIRouter(prefix="/authors", tags=["Authors"])

AUTHOR_SORT_FIELDS = frozenset({"id", "full_name", "country", "birth_year", "created_at"})


@router.get(
    "",
    response_model=PaginatedResponse[AuthorRead],
    status_code=status.HTTP_200_OK,
    summary="Список авторов",
    description=(
        "Возвращает постраничный список авторов с фильтрацией по поисковой строке (`q`), "
        "стране (`country`) и многополевой сортировкой (`sort`)."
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
    author_repo: Annotated[AuthorRepository, Depends(get_author_repository)],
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
    items, total = author_repo.list(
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
    author_repo: Annotated[AuthorRepository, Depends(get_author_repository)],
) -> dict[str, Any]:
    """Return details of a single author."""
    return author_repo.get_by_id(author_id)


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
    author_repo: Annotated[AuthorRepository, Depends(get_author_repository)],
    book_repo: Annotated[BookRepository, Depends(get_book_repository)],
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
    author_repo.get_by_id(author_id)
    sort_specs = parse_sort_param(sort, BOOK_SORT_FIELDS)
    items, total = book_repo.list(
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
        409: {"model": ErrorResponse, "description": "Автор уже существует"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def create_author(
    payload: AuthorCreate,
    author_repo: Annotated[AuthorRepository, Depends(get_author_repository)],
) -> dict[str, Any]:
    """Create a new author."""
    return author_repo.create(payload)


@router.patch(
    "/{author_id}",
    response_model=AuthorRead,
    status_code=status.HTTP_200_OK,
    summary="Частичное обновление автора",
    description="Обновляет только переданные поля автора. Возвращает 404, 409 или 422 при ошибках.",
    responses={
        404: {"model": ErrorResponse, "description": "Автор не найден"},
        409: {"model": ErrorResponse, "description": "Конфликт уникальности автора"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации данных"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def update_author(
    author_id: Annotated[int, Path(ge=1, description="Идентификатор автора", examples=[1])],
    payload: AuthorUpdate,
    author_repo: Annotated[AuthorRepository, Depends(get_author_repository)],
) -> dict[str, Any]:
    """Partially update an existing author."""
    return author_repo.update(author_id, payload)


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
    author_repo: Annotated[AuthorRepository, Depends(get_author_repository)],
    book_repo: Annotated[BookRepository, Depends(get_book_repository)],
) -> Response:
    """Delete an author if they have no associated books."""
    author_repo.get_by_id(author_id)
    if book_repo.has_books_by_author(author_id):
        raise ConflictError(
            f"Невозможно удалить автора с id={author_id}, пока в каталоге есть его книги",
            field="author_id",
        )
    author_repo.delete(author_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
