"""Authentication router (/api/v1/auth): register, OAuth2 token, refresh, and current user."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.dependencies import get_auth_service, get_current_user
from app.models.user import User
from app.schemas.auth import RefreshRequest, TokenPair, UserRead, UserRegister
from app.schemas.common import ErrorResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Регистрация нового читателя",
    description=(
        "Создаёт учётную запись с ролью `member`, валидирует пароль "
        "(минимум 8 символов, буквы и цифры) и сохраняет bcrypt-хеш. "
        "Возвращает 409 при занятом e-mail."
    ),
    responses={
        409: {"model": ErrorResponse, "description": "Пользователь с таким e-mail уже существует"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации e-mail или пароля"},
        429: {"model": ErrorResponse, "description": "Превышен лимит запросов"},
    },
)
def register_user(
    payload: UserRegister,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Register a new member account."""
    return auth_service.register(payload)


@router.post(
    "/token",
    response_model=TokenPair,
    status_code=status.HTTP_200_OK,
    summary="Вход по OAuth2 password flow (выдача access и refresh JWT)",
    description=(
        "Принимает `username` (e-mail) и `password` в формате `application/x-www-form-urlencoded`. "
        "При любой неудаче возвращает единое сообщение «Неверный e-mail или пароль» (401). "
        "Защищён ограничением частоты запросов (5 попыток за 5 минут -> 429)."
    ),
    responses={
        401: {"model": ErrorResponse, "description": "Неверный e-mail или пароль"},
        429: {"model": ErrorResponse, "description": "Слишком много попыток входа"},
    },
)
def login_for_tokens(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPair:
    """Issue access and refresh JWT tokens via OAuth2 password flow."""
    return auth_service.login(email=form_data.username, password=form_data.password)


@router.post(
    "/refresh",
    response_model=TokenPair,
    status_code=status.HTTP_200_OK,
    summary="Обновление access-токена по refresh-токену",
    description="Проверяет подпись, срок действия и тип refresh-токена, выдавая новую пару JWT.",
    responses={
        401: {"model": ErrorResponse, "description": "Недействительный или истёкший refresh-токен"},
        422: {"model": ErrorResponse, "description": "Ошибка валидации тела запроса"},
    },
)
def refresh_tokens(
    payload: RefreshRequest,
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPair:
    """Exchange a valid refresh token for a fresh token pair."""
    return auth_service.refresh(payload.refresh_token)


@router.get(
    "/me",
    response_model=UserRead,
    status_code=status.HTTP_200_OK,
    summary="Данные текущего аутентифицированного пользователя",
    description="Возвращает публичный профиль текущего пользователя (без password_hash).",
    responses={
        401: {"model": ErrorResponse, "description": "Отсутствует или недействителен access-токен"},
    },
)
def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Return the authenticated user's public fields."""
    return current_user
