"""Per-request correlation ID stored in contextvars for structured logging and error responses."""

from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


def get_request_id() -> str:
    """Return the active HTTP request's correlation ID."""
    return request_id_var.get()
