"""Domain service for user registration, OAuth2 login, and JWT refresh."""

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenPair, UserRegister

INVALID_CREDENTIALS_MSG = "Неверный e-mail или пароль"


class AuthService:
    """Orchestrates authentication rules and password hashing."""

    def __init__(self, session: Session, user_repo: UserRepository) -> None:
        self._session = session
        self._user_repo = user_repo

    def register(self, payload: UserRegister) -> User:
        """Register a new member account; raises 409 if email is already taken."""
        if self._user_repo.get_by_email(payload.email) is not None:
            raise ConflictError(
                f"Пользователь с e-mail «{payload.email}» уже зарегистрирован",
                field="email",
            )

        user = User(
            email=payload.email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role="member",
            is_active=True,
        )
        try:
            self._user_repo.add(user)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return user

    def login(self, *, email: str, password: str) -> TokenPair:
        """Authenticate via email/password with a single generic error message on failure."""
        user = self._user_repo.get_by_email(email)
        if user is None:
            verify_dummy_password(password)
            raise UnauthorizedError(INVALID_CREDENTIALS_MSG)

        if not verify_password(password, user.password_hash) or not user.is_active:
            raise UnauthorizedError(INVALID_CREDENTIALS_MSG)

        return TokenPair(
            access_token=create_access_token(user_id=user.id, role=user.role),
            refresh_token=create_refresh_token(user_id=user.id, role=user.role),
        )

    def refresh(self, refresh_token: str) -> TokenPair:
        """Issue a fresh access + refresh token pair from a valid refresh token."""
        claims = decode_token(refresh_token, expected_type="refresh")
        user = self._user_repo.get_by_id(claims.sub)
        if user is None or not user.is_active:
            raise UnauthorizedError("Пользователь не найден или деактивирован")

        return TokenPair(
            access_token=create_access_token(user_id=user.id, role=user.role),
            refresh_token=create_refresh_token(user_id=user.id, role=user.role),
        )
