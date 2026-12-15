"""SQLAlchemy repository for User accounts (SQL queries only)."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Data-access layer for User ORM entities."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, user_id: int) -> User | None:
        """Fetch a user by primary key."""
        return self._session.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        """Fetch a user by case-insensitive email address."""
        normalized = email.strip().lower()
        stmt = select(User).where(func.lower(User.email) == normalized)
        return self._session.scalar(stmt)

    def add(self, user: User) -> User:
        """Stage a new User entity and flush to populate its generated ID."""
        self._session.add(user)
        self._session.flush()
        return user
