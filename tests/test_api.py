"""Automated integration test suite for BookNest REST API on PostgreSQL (Lab 8)."""

from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app.config import settings
from app.main import create_app

SEED_SQL_PATH = Path(__file__).resolve().parent.parent / "db" / "seed.sql"


def _reset_seed_data(engine: Any) -> None:
    """Re-seed PostgreSQL with db/seed.sql (keeping Alembic schema untouched)."""
    raw_sql = SEED_SQL_PATH.read_text(encoding="utf-8")
    with engine.connect() as conn:
        raw_conn = conn.connection
        with raw_conn.cursor() as cur:
            cur.execute(raw_sql)
        raw_conn.commit()


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """Create an isolated FastAPI TestClient backed by freshly seeded PostgreSQL."""
    previous_rate_limit = settings.rate_limit_enabled
    settings.rate_limit_enabled = False
    app = create_app()
    _reset_seed_data(app.state.engine)
    with TestClient(app) as test_client:
        yield test_client
    settings.rate_limit_enabled = previous_rate_limit


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert "X-Process-Time-Ms" in response.headers
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == settings.app_name


def test_list_books_pagination_filters_and_no_n_plus_1(client: TestClient) -> None:
    queries: list[str] = []

    def _capture_sql(
        _conn: Any,
        _cursor: Any,
        statement: str,
        _params: Any,
        _context: Any,
        _executemany: bool,
    ) -> None:
        queries.append(statement)

    engine = client.app.state.engine  # type: ignore[union-attr]
    event.listen(engine, "before_cursor_execute", _capture_sql)
    try:
        response = client.get(
            "/api/v1/books",
            params={"page": 1, "size": 30, "sort": "-year,title"},
        )
    finally:
        event.remove(engine, "before_cursor_execute", _capture_sql)

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 30
    assert data["page"] == 1
    assert data["size"] == 30
    assert len(data["items"]) == 30
    assert data["items"][0]["year"] >= data["items"][1]["year"]
    # Constant query count via selectinload (no N+1: 30 books must NOT trigger 30+ queries)
    assert len(queries) <= 5, f"Expected <=5 SQL queries with selectinload, got {len(queries)}"

    # Filter available_only & genre (M:N via book_genres)
    filtered = client.get(
        "/api/v1/books",
        params={"genre": "architecture", "available_only": True},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 13
    assert all(b["available_copies"] > 0 for b in filtered.json()["items"])

    # Search by query
    searched = client.get("/api/v1/books", params={"q": "TeX"})
    assert searched.status_code == 200
    assert searched.json()["total"] == 1


def test_books_invalid_sort_returns_422(client: TestClient) -> None:
    response = client.get("/api/v1/books", params={"sort": "nonexistent_field"})
    assert response.status_code == 422
    assert response.json()["error"] == "VALIDATION_ERROR"


def test_book_full_crud_and_error_branches(client: TestClient) -> None:
    create_payload = {
        "title": "Новая книга о PostgreSQL",
        "author_id": 1,
        "isbn": "978-5-4461-8888-1",
        "genre": "computer-science",
        "year": 2024,
        "pages": 410,
        "total_copies": 4,
        "available_copies": 4,
        "description": "Практика проектирования реляционных баз данных.",
    }
    # 1. Create -> 201
    created = client.post("/api/v1/books", json=create_payload)
    assert created.status_code == 201
    book = created.json()
    book_id = book["id"]
    assert book["title"] == "Новая книга о PostgreSQL"
    assert book["genre"] == "computer-science"

    # 2. Duplicate ISBN -> 409
    dup = client.post("/api/v1/books", json=create_payload)
    assert dup.status_code == 409
    assert dup.json()["error"] == "CONFLICT"

    # 3. Validation error (available_copies > total_copies) -> 422
    invalid_payload = {**create_payload, "isbn": "978-5-4461-9999-1", "available_copies": 10}
    invalid = client.post("/api/v1/books", json=invalid_payload)
    assert invalid.status_code == 422
    assert invalid.json()["error"] == "VALIDATION_ERROR"

    # 4. Read details -> 200 and missing -> 404
    detail = client.get(f"/api/v1/books/{book_id}")
    assert detail.status_code == 200
    assert detail.json()["isbn"] == "978-5-4461-8888-1"

    missing = client.get("/api/v1/books/999999")
    assert missing.status_code == 404
    assert missing.json()["error"] == "NOT_FOUND"

    # 5. Partial update (PATCH) -> 200
    patched = client.patch(f"/api/v1/books/{book_id}", json={"available_copies": 1})
    assert patched.status_code == 200
    assert patched.json()["available_copies"] == 1
    assert patched.json()["title"] == "Новая книга о PostgreSQL"

    # 6. Delete -> 204 with empty body, then 404 on repeat
    deleted = client.delete(f"/api/v1/books/{book_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    deleted_again = client.delete(f"/api/v1/books/{book_id}")
    assert deleted_again.status_code == 404


def test_authors_crud_and_nested_books(client: TestClient) -> None:
    nested = client.get("/api/v1/authors/1/books")
    assert nested.status_code == 200
    assert nested.json()["total"] == 6

    assert client.get("/api/v1/authors/9999/books").status_code == 404

    created = client.post(
        "/api/v1/authors",
        json={
            "full_name": "  Никлаус   Вирт ",
            "country": "Швейцария",
            "birth_year": 1934,
            "death_year": 2024,
            "bio": "Создатель языка Pascal и автор «Алгоритмы + структуры данных = программы».",
        },
    )
    assert created.status_code == 201
    author = created.json()
    assert author["full_name"] == "Никлаус Вирт"

    dup = client.post(
        "/api/v1/authors",
        json={"full_name": "Никлаус Вирт", "country": "Швейцария", "birth_year": 1934},
    )
    assert dup.status_code == 409

    updated = client.patch(
        f"/api/v1/authors/{author['id']}",
        json={"bio": "Лауреат премии Тьюринга."},
    )
    assert updated.status_code == 200
    assert updated.json()["bio"] == "Лауреат премии Тьюринга."

    # Deleting seeded author #1 with books -> 409
    assert client.delete("/api/v1/authors/1").status_code == 409

    # Deleting newly created author without books -> 204
    ok_delete = client.delete(f"/api/v1/authors/{author['id']}")
    assert ok_delete.status_code == 204
    assert ok_delete.content == b""


def test_patch_rejects_explicit_null_on_required_fields(client: TestClient) -> None:
    assert client.patch("/api/v1/books/1", json={"title": None}).status_code == 422
    ok_book = client.patch("/api/v1/books/1", json={"description": None})
    assert ok_book.status_code == 200
    assert ok_book.json()["description"] is None

    assert client.patch("/api/v1/books/1", json={"available_copies": 99}).status_code == 422
    assert client.patch("/api/v1/authors/1", json={"full_name": None}).status_code == 422
    assert client.patch("/api/v1/authors/1", json={"death_year": 1900}).status_code == 422


def test_transactional_loan_issue_conflict_and_return(client: TestClient) -> None:
    # Book #5 has total_copies=2, available_copies=1 in db/seed.sql
    first_loan = client.post("/api/v1/loans", json={"book_id": 5, "user_id": 9})
    assert first_loan.status_code == 201
    loan_id = first_loan.json()["id"]
    assert first_loan.json()["status"] == "active"

    # Available copies must now be 0
    book_after_issue = client.get("/api/v1/books/5").json()
    assert book_after_issue["available_copies"] == 0

    # Issuing the same book again when available_copies == 0 -> 409 Conflict
    conflict = client.post("/api/v1/loans", json={"book_id": 5, "user_id": 10})
    assert conflict.status_code == 409
    assert conflict.json()["error"] == "CONFLICT"

    # Returning the loan restores available_copies to 1
    returned = client.patch(f"/api/v1/loans/{loan_id}")
    assert returned.status_code == 200
    assert returned.json()["status"] == "returned"
    assert returned.json()["returned_at"] is not None
    assert client.get("/api/v1/books/5").json()["available_copies"] == 1

    # Returning the same loan twice -> 409 Conflict
    assert client.patch(f"/api/v1/loans/{loan_id}").status_code == 409


def test_overdue_loans_sql_view_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/loans/overdue", params={"page": 1, "size": 10})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 6
    assert len(body["items"]) == 6
    assert body["items"][0]["days_overdue"] >= body["items"][-1]["days_overdue"]
    assert body["items"][0]["student_card_no"] is not None

    # Confirm the database actually has the v_overdue_loans SQL VIEW
    engine = client.app.state.engine  # type: ignore[union-attr]
    with engine.connect() as conn:
        view_exists = conn.scalar(
            text(
                "SELECT COUNT(*) FROM information_schema.views "
                "WHERE table_name = 'v_overdue_loans'"
            )
        )
    assert view_exists == 1


def test_rate_limit_middleware_triggers_429() -> None:
    prev_enabled = settings.rate_limit_enabled
    prev_max = settings.rate_limit_max_requests
    settings.rate_limit_enabled = True
    settings.rate_limit_max_requests = 2
    try:
        app = create_app()
        _reset_seed_data(app.state.engine)
        with TestClient(app) as limited_client:
            for idx in range(2):
                resp = limited_client.post(
                    "/api/v1/authors",
                    json={
                        "full_name": f"Тестовый Автор {idx}",
                        "country": "Россия",
                        "birth_year": 1980 + idx,
                    },
                )
                assert resp.status_code == 201

            blocked = limited_client.post(
                "/api/v1/authors",
                json={
                    "full_name": "Третий Автор",
                    "country": "Россия",
                    "birth_year": 1990,
                },
            )
            assert blocked.status_code == 429
            assert blocked.json()["error"] == "RATE_LIMIT_EXCEEDED"
    finally:
        settings.rate_limit_enabled = prev_enabled
        settings.rate_limit_max_requests = prev_max
