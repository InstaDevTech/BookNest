"""Password hashing (bcrypt via passlib) and HS256 JWT creation / verification."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from jwt import InvalidTokenError
from passlib.context import CryptContext

from app.config import settings
from app.core.exceptions import UnauthorizedError

TokenType = Literal["access", "refresh"]

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Pre-computed dummy hash used to equalize response time when an email does not exist
_DUMMY_BCRYPT_HASH = "$2b$12$rRlX7MX3dvm.A23KILygtuC./6NBsYgGmXbYbZjMBZoVRJPeQ6LSi"


@dataclass(frozen=True, slots=True)
class TokenPayload:
    """Validated JWT claims (contains ONLY sub, role, exp, iat, type)."""

    sub: int
    role: str
    token_type: TokenType


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt via passlib."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    return pwd_context.verify(plain_password, password_hash)


def verify_dummy_password(plain_password: str) -> None:
    """Perform a constant-cost bcrypt check to mitigate user enumeration timing."""
    pwd_context.verify(plain_password, _DUMMY_BCRYPT_HASH)


def _encode_token(*, user_id: int, role: str, token_type: TokenType, delta: timedelta) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + delta).timestamp()),
        "type": token_type,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(*, user_id: int, role: str) -> str:
    """Issue a short-lived HS256 access token (default 20 minutes)."""
    return _encode_token(
        user_id=user_id,
        role=role,
        token_type="access",
        delta=timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(*, user_id: int, role: str) -> str:
    """Issue a refresh token valid up to 7 days."""
    return _encode_token(
        user_id=user_id,
        role=role,
        token_type="refresh",
        delta=timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str, *, expected_type: TokenType) -> TokenPayload:
    """Decode and validate an HS256 JWT token, enforcing its expected type."""
    try:
        raw = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "exp", "iat", "type"]},
        )
    except InvalidTokenError as exc:
        raise UnauthorizedError("Недействительный или истёкший токен доступа") from exc

    token_type = raw.get("type")
    if token_type != expected_type:
        raise UnauthorizedError("Недопустимый тип токена")

    try:
        user_id = int(raw["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError("Некорректный идентификатор пользователя в токене") from exc

    role = raw.get("role")
    if not isinstance(role, str) or role not in ("member", "librarian"):
        raise UnauthorizedError("Некорректная роль в токене")

    return TokenPayload(sub=user_id, role=role, token_type=expected_type)
