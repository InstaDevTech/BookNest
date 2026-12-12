"""Automated test suite for BookNest REST API (Lab 7)."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import create_app


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """Create an isolated FastAPI TestClient with fresh in-memory repositories."""
    previous_rate_limit = settings.rate_limit_enabled
    settings.rate_limit_enabled = False
    app = create_app(seed_data=True)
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


def test_list_books_pagination_and_filters(client: TestClient) -> None:
    response = client.get("/api/v1/books", params={"page": 1, "size": 2, "sort": "-year,title"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 6
    assert data["page"] == 1
    assert data["size"] == 2
    assert len(data["items"]) == 2
    assert data["items"][0]["year"] >= data["items"][1]["year"]
    # Verify internal storage field is stripped by response_model
    assert "internal_shelf_note" not in data["items"][0]

    # Filter available_only & genre
    filtered = client.get(
        "/api/v1/books",
        params={"genre": "architecture", "available_only": True},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2
    assert all(b["available_copies"] > 0 for b in filtered.json()["items"])

    # Search by query
    searched = client.get("/api/v1/books", params={"q": "SICP"})
    assert searched.status_code == 200
    assert searched.json()["total"] == 1


def test_books_invalid_sort_returns_422(client: TestClient) -> None:
    response = client.get("/api/v1/books", params={"sort": "nonexistent_field"})
    assert response.status_code == 422
    assert response.json()["error"] == "VALIDATION_ERROR"


def test_book_full_crud_and_error_branches(client: TestClient) -> None:
    # 1. Create -> 201
    create_payload = {
        "title": "Чистая архитектура",
        "author_id": 1,
        "isbn": "978-5-4461-0772-8",
        "genre": "architecture",
        "year": 2018,
        "pages": 352,
        "total_copies": 4,
        "available_copies": 4,
        "description": "Искусство разработки программного обеспечения.",
    }
    created = client.post("/api/v1/books", json=create_payload)
    assert created.status_code == 201
    book = created.json()
    book_id = book["id"]
    assert book["title"] == "Чистая архитектура"
    assert "internal_shelf_note" not in book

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
    assert detail.json()["isbn"] == "978-5-4461-0772-8"

    missing = client.get("/api/v1/books/999999")
    assert missing.status_code == 404
    assert missing.json()["error"] == "NOT_FOUND"

    # 5. Partial update (PATCH) -> 200
    patched = client.patch(f"/api/v1/books/{book_id}", json={"available_copies": 1})
    assert patched.status_code == 200
    assert patched.json()["available_copies"] == 1
    assert patched.json()["title"] == "Чистая архитектура"

    # 6. Delete -> 204 with empty body, then 404 on repeat
    deleted = client.delete(f"/api/v1/books/{book_id}")
    assert deleted.status_code == 204
    assert deleted.content == b""

    deleted_again = client.delete(f"/api/v1/books/{book_id}")
    assert deleted_again.status_code == 404


def test_authors_crud_and_nested_books(client: TestClient) -> None:
    # Nested books for seeded author #1
    nested = client.get("/api/v1/authors/1/books")
    assert nested.status_code == 200
    assert nested.json()["total"] == 1

    # Nested books for missing author -> 404
    assert client.get("/api/v1/authors/9999/books").status_code == 404

    # Create author -> 201
    created = client.post(
        "/api/v1/authors",
        json={
            "full_name": "  Дональд   Кнут ",
            "country": "США",
            "birth_year": 1938,
            "bio": "Автор «Искусства программирования».",
        },
    )
    assert created.status_code == 201
    author = created.json()
    assert author["full_name"] == "Дональд Кнут"
    assert "internal_audit_tag" not in author

    # Duplicate author -> 409
    dup = client.post(
        "/api/v1/authors",
        json={"full_name": "Дональд Кнут", "country": "США", "birth_year": 1938},
    )
    assert dup.status_code == 409

    # PATCH author -> 200
    updated = client.patch(
        f"/api/v1/authors/{author['id']}",
        json={"bio": "Почётный профессор Стэнфорда."},
    )
    assert updated.status_code == 200
    assert updated.json()["bio"] == "Почётный профессор Стэнфорда."

    # Deleting seeded author #1 with books -> 409
    conflict_delete = client.delete("/api/v1/authors/1")
    assert conflict_delete.status_code == 409

    # Deleting newly created author without books -> 204
    ok_delete = client.delete(f"/api/v1/authors/{author['id']}")
    assert ok_delete.status_code == 204
    assert ok_delete.content == b""


def test_patch_rejects_explicit_null_on_required_fields(client: TestClient) -> None:
    # Non-nullable book fields cannot be explicitly set to null
    bad_book_patch = client.patch("/api/v1/books/1", json={"title": None})
    assert bad_book_patch.status_code == 422
    assert bad_book_patch.json()["error"] == "VALIDATION_ERROR"

    # Nullable book field (description) can be cleared with null
    ok_book_patch = client.patch("/api/v1/books/1", json={"description": None})
    assert ok_book_patch.status_code == 200
    assert ok_book_patch.json()["description"] is None

    # Cross-field merged validation on partial book update -> 422
    bad_copies = client.patch("/api/v1/books/1", json={"available_copies": 99})
    assert bad_copies.status_code == 422
    assert bad_copies.json()["error"] == "VALIDATION_ERROR"

    # Non-nullable author fields cannot be explicitly set to null
    bad_author_patch = client.patch("/api/v1/authors/1", json={"full_name": None})
    assert bad_author_patch.status_code == 422
    assert bad_author_patch.json()["error"] == "VALIDATION_ERROR"

    # Cross-field merged validation on partial author update -> 422
    bad_death = client.patch("/api/v1/authors/1", json={"death_year": 1900})
    assert bad_death.status_code == 422
    assert bad_death.json()["error"] == "VALIDATION_ERROR"


def test_rate_limit_middleware_triggers_429() -> None:
    prev_enabled = settings.rate_limit_enabled
    prev_max = settings.rate_limit_max_requests
    settings.rate_limit_enabled = True
    settings.rate_limit_max_requests = 2
    try:
        app = create_app(seed_data=True)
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
