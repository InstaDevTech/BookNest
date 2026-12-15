"""Pydantic schemas for JWT authentication and user profiles (no password_hash in output)."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

UserRole = Literal["member", "librarian"]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserRegister(BaseModel):
    """Registration payload for POST /api/v1/auth/register (role is always 'member')."""

    email: str = Field(
        ...,
        min_length=5,
        max_length=255,
        description="Электронная почта пользователя",
        examples=["new.reader@edu.ektu.kz"],
    )
    full_name: str = Field(
        ...,
        min_length=2,
        max_length=120,
        description="Полное имя читателя",
        examples=["Алексей Смирнов"],
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Пароль: минимум 8 символов, должен содержать буквы и цифры",
        examples=["Reader2026"],
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_RE.match(cleaned):
            raise ValueError("Некорректный формат адреса электронной почты")
        return cleaned

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.strip().split())
        if len(cleaned) < 2:
            raise ValueError("Имя должно содержать не менее 2 непробельных символов")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Пароль должен содержать минимум 8 символов")
        has_letter = any(ch.isalpha() for ch in value)
        has_digit = any(ch.isdigit() for ch in value)
        if not (has_letter and has_digit):
            raise ValueError("Пароль должен содержать как минимум одну букву и одну цифру")
        return value


class UserRead(BaseModel):
    """Public user representation — intentionally excludes password_hash."""

    id: int = Field(..., ge=1)
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenPair(BaseModel):
    """JWT access and refresh token pair returned by /auth/token and /auth/refresh."""

    access_token: str = Field(..., description="Короткоживущий JWT access-токен")
    refresh_token: str = Field(..., description="Refresh-токен для обновления access-токена")
    token_type: Literal["bearer"] = Field(default="bearer", description="Тип токена (Bearer)")


class RefreshRequest(BaseModel):
    """Request body for POST /api/v1/auth/refresh."""

    refresh_token: str = Field(..., min_length=10, description="Действующий refresh-токен")

    model_config = ConfigDict(extra="forbid")
