"""Application configuration for BookNest REST API."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables with sensible defaults."""

    app_name: str = "BookNest API"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    debug: bool = False
    log_level: str = "INFO"

    # Simple in-memory rate limiting for mutating requests (POST, PATCH, DELETE)
    rate_limit_enabled: bool = True
    rate_limit_max_requests: int = 30
    rate_limit_window_seconds: int = 60

    model_config = SettingsConfigDict(
        env_prefix="BOOKNEST_",
        env_file=".env",
        extra="ignore",
    )


settings = Settings()
