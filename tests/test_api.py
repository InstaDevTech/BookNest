"""Automated integration test suite for BookNest API with JWT Auth, RBAC, IDOR, CORS (Lab 9)."""

from collections.abc import Generator
from pathlib import Path
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app.config import settings
from app.main import create_app

SEED_SQL_PATH = Path(__file__).resolve().parent.parent / "db" / "seed.sql"

MEMBER_EMAIL = "ivan.petrov@edu.ektu.kz"  # user_id=1 (has loans 1, 15, 16)
MEMBER2_EMAIL = "anna.sokolova@edu.ektu.kz"  # user_id=2 (has loans 2, 9, 17)
MEMBER_NO_LOANS_EMAIL = "alexey.zaitsev@edu.ektu.kz"  # user_id=9
LIBRARIAN_EMAIL = "maria.novikova@edu.ektu.kz"  # user_id=8
SEED_PASSWORD = "BookNest123"


def _reset_seed_data(engine: Any) -> None:
    """Re-seed PostgreSQL with db/seed.sql (keeping Alembic schema untouched)."""
    raw_sql = SEED_SQL_PATH.read_text(encoding="utf-8")
    with engine.connect() as conn:
        raw_conn = conn.connection
        with raw_conn.cursor() as cur:
            cur.execute(raw_sql)
        raw_conn.commit()


def _login_headers(client: TestClient, email: str, password: str = SEED_PASSWORD) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/token",
        data={"username": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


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
    assert response.json()["status"] == "ok"


def test_auth_register_login_refresh_me_and_token_claims(client: TestClient) -> None:
    # Weak password -> 422
    weak = client.post(
        "/api/v1/auth/register",
        json={"email": "weak@edu.ektu.kz", "full_name": "Тест", "password": "onlyletters"},
    )
    assert weak.status_code == 422

    # Valid registration -> 201, role='member', no password_hash in response
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.reader@edu.ektu.kz",
            "full_name": "Новый Читатель",
            "password": "Pass1234",
        },
    )
    assert reg.status_code == 201
    user = reg.json()
    assert user["role"] == "member"
    assert "password_hash" not in user

    # Duplicate email -> 409
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "NEW.READER@edu.ektu.kz", "full_name": "Дубль", "password": "Pass1234"},
    )
    assert dup.status_code == 409

    # Identical error message for missing email vs wrong password
    bad_email = client.post(
        "/api/v1/auth/token",
        data={"username": "nobody@edu.ektu.kz", "password": "Pass1234"},
    )
    bad_pass = client.post(
        "/api/v1/auth/token",
        data={"username": "new.reader@edu.ektu.kz", "password": "WrongPassword9"},
    )
    assert bad_email.status_code == 401
    assert bad_pass.status_code == 401
    assert bad_email.json()["message"] == bad_pass.json()["message"]

    # Valid login -> access + refresh tokens with minimal claims only
    tok = client.post(
        "/api/v1/auth/token",
        data={"username": "new.reader@edu.ektu.kz", "password": "Pass1234"},
    )
    assert tok.status_code == 200
    pair = tok.json()
    claims = jwt.decode(
        pair["access_token"],
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    assert set(claims.keys()) == {"sub", "role", "exp", "iat", "type"}
    assert claims["type"] == "access"
    assert claims["role"] == "member"

    # GET /auth/me with access token -> 200 (no password_hash); with refresh token -> 401
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {pair['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "new.reader@edu.ektu.kz"
    assert "password_hash" not in me.json()

    wrong_type = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {pair['refresh_token']}"},
    )
    assert wrong_type.status_code == 401

    # POST /auth/refresh -> 200 with fresh tokens
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert refreshed.status_code == 200
    assert "access_token" in refreshed.json()


def test_rbac_matrix_guest_member_librarian(client: TestClient) -> None:
    member_h = _login_headers(client, MEMBER_EMAIL)
    librarian_h = _login_headers(client, LIBRARIAN_EMAIL)
    book_payload = {
        "title": "Книга для RBAC теста",
        "author_id": 1,
        "isbn": "978-5-4461-7777-1",
        "genre": "programming",
        "year": 2024,
        "pages": 250,
        "total_copies": 3,
        "available_copies": 3,
    }

    # 1. GET /books -> 200 for guest, member, librarian
    assert client.get("/api/v1/books").status_code == 200
    assert client.get("/api/v1/books", headers=member_h).status_code == 200
    assert client.get("/api/v1/books", headers=librarian_h).status_code == 200

    # 2. POST /books -> 401 guest, 403 member, 201 librarian
    assert client.post("/api/v1/books", json=book_payload).status_code == 401
    assert client.post("/api/v1/books", json=book_payload, headers=member_h).status_code == 403
    created = client.post("/api/v1/books", json=book_payload, headers=librarian_h)
    assert created.status_code == 201
    book_id = created.json()["id"]

    # 3. PATCH /books/{id} -> 401 guest, 403 member, 200 librarian
    assert client.patch(f"/api/v1/books/{book_id}", json={"pages": 260}).status_code == 401
    assert (
        client.patch(f"/api/v1/books/{book_id}", json={"pages": 260}, headers=member_h).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/books/{book_id}", json={"pages": 260}, headers=librarian_h
        ).status_code
        == 200
    )

    # 4. DELETE /books/{id} -> 401 guest, 403 member, 204 librarian
    assert client.delete(f"/api/v1/books/{book_id}").status_code == 401
    assert client.delete(f"/api/v1/books/{book_id}", headers=member_h).status_code == 403
    assert client.delete(f"/api/v1/books/{book_id}", headers=librarian_h).status_code == 204

    # 5. GET /loans/overdue -> 401 guest, 403 member, 200 librarian
    assert client.get("/api/v1/loans/overdue").status_code == 401
    assert client.get("/api/v1/loans/overdue", headers=member_h).status_code == 403
    assert client.get("/api/v1/loans/overdue", headers=librarian_h).status_code == 200


def test_idor_foreign_loan_returns_404_not_403(client: TestClient) -> None:
    member1_h = _login_headers(client, MEMBER_EMAIL)  # owns loan_id=1
    member2_h = _login_headers(client, MEMBER2_EMAIL)  # owns loan_id=2
    librarian_h = _login_headers(client, LIBRARIAN_EMAIL)

    # Own loan -> 200
    assert client.get("/api/v1/loans/1", headers=member1_h).status_code == 200
    # Foreign loan -> 404 (NOT 403!)
    foreign_get = client.get("/api/v1/loans/2", headers=member1_h)
    assert foreign_get.status_code == 404
    assert foreign_get.json()["error"] == "NOT_FOUND"
    # Foreign loan return -> 404 (NOT 403!)
    assert client.patch("/api/v1/loans/9", headers=member1_h).status_code == 404
    # Librarian can read any loan -> 200
    assert client.get("/api/v1/loans/2", headers=librarian_h).status_code == 200
    # Member list only shows own loans; librarian sees all 20
    assert client.get("/api/v1/loans", headers=member2_h).json()["total"] == 3
    assert client.get("/api/v1/loans", headers=librarian_h).json()["total"] == 20


def test_transactional_loan_issue_conflict_and_return(client: TestClient) -> None:
    member_h = _login_headers(client, MEMBER_NO_LOANS_EMAIL)
    librarian_h = _login_headers(client, LIBRARIAN_EMAIL)

    # Member cannot borrow on behalf of another user -> 403
    foreign_borrow = client.post(
        "/api/v1/loans",
        json={"book_id": 5, "user_id": 1},
        headers=member_h,
    )
    assert foreign_borrow.status_code == 403

    # Book #5 has available_copies=1 -> first borrow succeeds (201)
    first_loan = client.post("/api/v1/loans", json={"book_id": 5}, headers=member_h)
    assert first_loan.status_code == 201
    loan_id = first_loan.json()["id"]
    assert client.get("/api/v1/books/5").json()["available_copies"] == 0

    # Second borrow when available_copies == 0 -> 409 Conflict
    conflict = client.post("/api/v1/loans", json={"book_id": 5, "user_id": 10}, headers=librarian_h)
    assert conflict.status_code == 409

    # Member returns own loan -> 200, available_copies restored to 1
    returned = client.patch(f"/api/v1/loans/{loan_id}", headers=member_h)
    assert returned.status_code == 200
    assert returned.json()["status"] == "returned"
    assert client.get("/api/v1/books/5").json()["available_copies"] == 1


def test_list_books_no_n_plus_1_and_overdue_view(client: TestClient) -> None:
    queries: list[str] = []

    def _capture_sql(
        _conn: Any, _cur: Any, stmt: str, _params: Any, _ctx: Any, _many: bool
    ) -> None:
        queries.append(stmt)

    engine = client.app.state.engine  # type: ignore[union-attr]
    event.listen(engine, "before_cursor_execute", _capture_sql)
    try:
        resp = client.get("/api/v1/books", params={"page": 1, "size": 30, "sort": "-year,title"})
    finally:
        event.remove(engine, "before_cursor_execute", _capture_sql)

    assert resp.status_code == 200
    assert resp.json()["total"] == 30
    assert len(queries) <= 5

    librarian_h = _login_headers(client, LIBRARIAN_EMAIL)
    overdue = client.get("/api/v1/loans/overdue", headers=librarian_h)
    assert overdue.status_code == 200
    assert overdue.json()["total"] == 6
    with engine.connect() as conn:
        view_exists = conn.scalar(
            text(
                "SELECT COUNT(*) FROM information_schema.views "
                "WHERE table_name = 'v_overdue_loans'"
            )
        )
    assert view_exists == 1


def test_cors_explicit_origin_allowlist(client: TestClient) -> None:
    allowed = client.options(
        "/api/v1/books",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = client.options(
        "/api/v1/books",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in blocked.headers


def test_login_rate_limit_triggers_429() -> None:
    prev_enabled = settings.rate_limit_enabled
    prev_auth_max = settings.auth_rate_limit_max_requests
    settings.rate_limit_enabled = True
    settings.auth_rate_limit_max_requests = 5
    try:
        app = create_app()
        _reset_seed_data(app.state.engine)
        with TestClient(app) as limited_client:
            for _ in range(5):
                resp = limited_client.post(
                    "/api/v1/auth/token",
                    data={"username": MEMBER_EMAIL, "password": "WrongPassword9"},
                )
                assert resp.status_code == 401

            blocked = limited_client.post(
                "/api/v1/auth/token",
                data={"username": MEMBER_EMAIL, "password": "WrongPassword9"},
            )
            assert blocked.status_code == 429
            assert blocked.json()["error"] == "RATE_LIMIT_EXCEEDED"
    finally:
        settings.rate_limit_enabled = prev_enabled
        settings.auth_rate_limit_max_requests = prev_auth_max
