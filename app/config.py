"""Application configuration for BookNest REST API."""

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables (.env)."""

    app_name: str = "BookNest API"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    debug: bool = False
    log_level: str = "INFO"

    # Database connection strings — exclusively from environment / .env
    database_url: str = Field(..., description="PostgreSQL SQLAlchemy connection URL")
    test_database_url: str | None = Field(
        default=None,
        description="Separate PostgreSQL URL for isolated pytest runs",
    )
    sql_echo: bool = False

    # JWT authentication — SECRET_KEY has NO default value and must come from env/.env
    secret_key: str = Field(
        ...,
        min_length=32,
        validation_alias=AliasChoices("SECRET_KEY", "BOOKNEST_SECRET_KEY"),
        description="HMAC secret key for signing HS256 JWT tokens",
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 20
    refresh_token_expire_days: int = 7

    # Explicit CORS allow-list (never '*' with allow_credentials=True)
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"],
        description="Allowed frontend origins for CORS",
    )

    # In-memory rate limiting: general mutating requests + stricter login limit (5 / 5 min)
    rate_limit_enabled: bool = True
    rate_limit_max_requests: int = 30
    rate_limit_window_seconds: int = 60
    auth_rate_limit_max_requests: int = 5
    auth_rate_limit_window_seconds: int = 300

    model_config = SettingsConfigDict(
        env_prefix="BOOKNEST_",
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
