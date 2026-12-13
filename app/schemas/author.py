"""Pydantic schemas for the Author resource (Create, Update, Read)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CURRENT_YEAR = datetime.now().year


class AuthorBase(BaseModel):
    """Shared fields and validation logic for Author schemas."""

    full_name: str = Field(
        ...,
        min_length=2,
        max_length=120,
        description="Полное имя автора",
        examples=["Роберт К. Мартин"],
    )
    country: str = Field(
        ...,
        min_length=2,
        max_length=80,
        description="Страна происхождения автора",
        examples=["США"],
    )
    birth_year: int = Field(
        ...,
        ge=1000,
        le=CURRENT_YEAR,
        description="Год рождения автора",
        examples=[1952],
    )
    death_year: int | None = Field(
        default=None,
        ge=1000,
        le=CURRENT_YEAR,
        description="Год смерти автора (если применимо)",
        examples=[None],
    )
    bio: str | None = Field(
        default=None,
        max_length=1000,
        description="Краткая биография автора",
        examples=["Инженер-программист, соавтор Agile Manifesto и автор книги «Чистый код»."],
    )

    @field_validator("full_name")
    @classmethod
    def normalize_and_validate_full_name(cls, value: str) -> str:
        """Trim redundant whitespace and ensure the name is not numeric-only."""
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Имя автора должно содержать не менее 2 непробельных символов")
        if not any(ch.isalpha() for ch in cleaned):
            raise ValueError("Имя автора должно содержать буквенные символы")
        return cleaned

    @model_validator(mode="after")
    def validate_life_years(self) -> "AuthorBase":
        """Ensure death_year is strictly greater than birth_year when provided."""
        if self.death_year is not None and self.death_year <= self.birth_year:
            raise ValueError("Год смерти должен быть больше года рождения")
        return self


class AuthorCreate(AuthorBase):
    """Schema for creating a new author via POST /api/v1/authors."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "full_name": "Мартин Фаулер",
                    "country": "Великобритания",
                    "birth_year": 1963,
                    "death_year": None,
                    "bio": "Специалист по архитектуре ПО и автор классической книги «Рефакторинг».",
                }
            ]
        },
    )


class AuthorUpdate(BaseModel):
    """Schema for partial update of an author via PATCH /api/v1/authors/{id}."""

    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=120,
        description="Обновлённое полное имя автора",
    )
    country: str | None = Field(
        default=None,
        min_length=2,
        max_length=80,
        description="Обновлённая страна автора",
    )
    birth_year: int | None = Field(
        default=None,
        ge=1000,
        le=CURRENT_YEAR,
        description="Обновлённый год рождения",
    )
    death_year: int | None = Field(
        default=None,
        ge=1000,
        le=CURRENT_YEAR,
        description="Обновлённый год смерти",
    )
    bio: str | None = Field(
        default=None,
        max_length=1000,
        description="Обновлённая биография",
    )

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "bio": "Обновлённая биография автора в каталоге BookNest.",
                }
            ]
        },
    )

    @field_validator("full_name")
    @classmethod
    def normalize_optional_full_name(cls, value: str | None) -> str | None:
        """Validate full_name only if it was passed in PATCH payload."""
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Имя автора должно содержать не менее 2 непробельных символов")
        if not any(ch.isalpha() for ch in cleaned):
            raise ValueError("Имя автора должно содержать буквенные символы")
        return cleaned

    @model_validator(mode="after")
    def validate_partial_constraints(self) -> "AuthorUpdate":
        """Reject explicit null on non-nullable fields and validate life years."""
        for field_name in ("full_name", "country", "birth_year"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"Поле «{field_name}» не может быть null")

        if (
            self.birth_year is not None
            and self.death_year is not None
            and self.death_year <= self.birth_year
        ):
            raise ValueError("Год смерти должен быть больше года рождения")
        return self


class AuthorRead(AuthorBase):
    """Public representation of an author returned by the API."""

    id: int = Field(..., ge=1, description="Уникальный идентификатор автора", examples=[1])
    created_at: datetime = Field(..., description="Дата и время добавления записи (UTC)")
    updated_at: datetime = Field(..., description="Дата и время последнего обновления записи (UTC)")

    model_config = ConfigDict(from_attributes=True)
