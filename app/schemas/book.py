"""Pydantic schemas for the Book resource (Create, Update, Read)."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CURRENT_YEAR = datetime.now().year

BookGenre = Literal[
    "programming",
    "architecture",
    "computer-science",
    "methodology",
    "fiction",
    "science",
]

ISBN_ALLOWED_RE = re.compile(r"^[0-9Xx\-\s]+$")


def validate_isbn_format(value: str) -> str:
    """Normalize ISBN string and verify that it matches ISBN-10 or ISBN-13 length."""
    raw = value.strip()
    if not ISBN_ALLOWED_RE.match(raw):
        raise ValueError("ISBN может содержать только цифры, дефисы, пробелы и символ X")
    digits_only = raw.replace("-", "").replace(" ", "").upper()
    if len(digits_only) == 13:
        if not digits_only.isdigit():
            raise ValueError("ISBN-13 должен состоять исключительно из 13 цифр")
        if not digits_only.startswith(("978", "979")):
            raise ValueError("ISBN-13 должен начинаться с префикса 978 или 979")
    elif len(digits_only) == 10:
        if not (digits_only[:9].isdigit() and (digits_only[9].isdigit() or digits_only[9] == "X")):
            raise ValueError("Некорректный формат ISBN-10")
    else:
        raise ValueError("ISBN должен содержать ровно 10 или 13 значащих символов")
    return raw


class BookBase(BaseModel):
    """Shared fields and validation logic for Book schemas."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=200,
        description="Название книги",
        examples=["Чистый код: создание, анализ и рефакторинг"],
    )
    author_id: int = Field(
        ...,
        ge=1,
        description="Идентификатор автора из ресурса /api/v1/authors",
        examples=[1],
    )
    isbn: str = Field(
        ...,
        min_length=10,
        max_length=20,
        description="Уникальный ISBN-10 или ISBN-13 книги",
        examples=["978-5-4461-0960-9"],
    )
    genre: BookGenre = Field(
        ...,
        description="Жанр книги из допустимого перечня",
        examples=["programming"],
    )
    year: int = Field(
        ...,
        ge=1450,
        le=CURRENT_YEAR,
        description="Год издания",
        examples=[2019],
    )
    pages: int = Field(
        ...,
        ge=1,
        le=10000,
        description="Количество страниц",
        examples=[464],
    )
    total_copies: int = Field(
        ...,
        ge=1,
        le=500,
        description="Общее количество экземпляров в библиотеке",
        examples=[5],
    )
    available_copies: int = Field(
        ...,
        ge=0,
        le=500,
        description="Количество свободных экземпляров, доступных к выдаче",
        examples=[3],
    )
    description: str | None = Field(
        default=None,
        max_length=2000,
        description="Аннотация книги",
        examples=["Практическое руководство по написанию чистого и поддерживаемого кода."],
    )

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank titles."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Название книги не может состоять только из пробелов")
        return cleaned

    @field_validator("isbn")
    @classmethod
    def check_isbn(cls, value: str) -> str:
        """Validate ISBN-10 / ISBN-13 format."""
        return validate_isbn_format(value)

    @model_validator(mode="after")
    def check_copies_consistency(self) -> "BookBase":
        """Ensure available_copies never exceeds total_copies."""
        if self.available_copies > self.total_copies:
            raise ValueError(
                "Количество доступных экземпляров (available_copies) "
                "не может превышать общее количество (total_copies)"
            )
        return self


class BookCreate(BookBase):
    """Schema for creating a new book via POST /api/v1/books."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "title": "Чистая архитектура",
                    "author_id": 1,
                    "isbn": "978-5-4461-0772-8",
                    "genre": "architecture",
                    "year": 2018,
                    "pages": 352,
                    "total_copies": 4,
                    "available_copies": 4,
                    "description": (
                        "Искусство разработки программного обеспечения от Роберта Мартина."
                    ),
                }
            ]
        },
    )


class BookUpdate(BaseModel):
    """Schema for partial update of a book via PATCH /api/v1/books/{id}."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    author_id: int | None = Field(default=None, ge=1)
    isbn: str | None = Field(default=None, min_length=10, max_length=20)
    genre: BookGenre | None = Field(default=None)
    year: int | None = Field(default=None, ge=1450, le=CURRENT_YEAR)
    pages: int | None = Field(default=None, ge=1, le=10000)
    total_copies: int | None = Field(default=None, ge=1, le=500)
    available_copies: int | None = Field(default=None, ge=0, le=500)
    description: str | None = Field(default=None, max_length=2000)

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "available_copies": 2,
                    "description": "Обновлённое описание книги в каталоге BookNest.",
                }
            ]
        },
    )

    @field_validator("title")
    @classmethod
    def clean_optional_title(cls, value: str | None) -> str | None:
        """Trim surrounding whitespace if title is provided."""
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Название книги не может состоять только из пробелов")
        return cleaned

    @field_validator("isbn")
    @classmethod
    def check_optional_isbn(cls, value: str | None) -> str | None:
        """Validate ISBN if provided in PATCH payload."""
        if value is None:
            return None
        return validate_isbn_format(value)

    @model_validator(mode="after")
    def check_partial_constraints(self) -> "BookUpdate":
        """Reject explicit null on non-nullable fields and validate copies consistency."""
        non_nullable = (
            "title",
            "author_id",
            "isbn",
            "genre",
            "year",
            "pages",
            "total_copies",
            "available_copies",
        )
        for field_name in non_nullable:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"Поле «{field_name}» не может быть null")

        if (
            self.available_copies is not None
            and self.total_copies is not None
            and self.available_copies > self.total_copies
        ):
            raise ValueError(
                "Количество доступных экземпляров (available_copies) "
                "не может превышать общее количество (total_copies)"
            )
        return self


class BookRead(BookBase):
    """Public representation of a book returned by the API (hides internal storage fields)."""

    id: int = Field(..., ge=1, description="Уникальный идентификатор книги", examples=[1])
    author_name: str = Field(
        ...,
        description="Полное имя автора книги",
        examples=["Роберт К. Мартин"],
    )
    created_at: datetime = Field(..., description="Дата и время создания записи (UTC)")
    updated_at: datetime = Field(..., description="Дата и время последнего обновления (UTC)")

    model_config = ConfigDict(from_attributes=True)
