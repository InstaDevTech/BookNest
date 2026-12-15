"""Transaction-isolated API integration test suite on separate booknest_test DB (Lab 10)."""

from collections.abc import Generator
from pathlib import Path
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event, text
from sqlalchemy.orm import Session

from alembic import command
from alembic.config import Config as AlembicConfig
from app.config import settings
from app.core.dependencies import get_db
from app.db.session import build_engine
from app.main import create_app

ROOT_DIR = Path(__file__).resolve().parent.parent
SEED_SQL_PATH = ROOT_DIR / "db" / "seed.sql"

MEMBER_EMAIL = "ivan.petrov@edu.ektu.kz"
MEMBER2_EMAIL = "anna.sokolova@edu.ektu.kz"
MEMBER_NO_LOANS_EMAIL = "alexey.zaitsev@edu.ektu.kz"
LIBRARIAN_EMAIL = "maria.novikova@edu.ektu.kz"
SEED_PASSWORD = "BookNest123"


def _resolve_test_db_url() -> str:
    if settings.test_database_url:
        return settings.test_database_url
    raise RuntimeError(
        "BOOKNEST_TEST_DATABASE_URL must be configured in .env so tests never touch the working DB"
    )


@pytest.fixture(scope="session")
def test_engine() -> Generator[Engine, None, None]:
    """Migrate and seed the dedicated test database once per test session."""
    test_url = _resolve_test_db_url()
    prev_db_url = settings.database_url
    settings.database_url = test_url
    try:
        alembic_cfg = AlembicConfig(str(ROOT_DIR / "alembic.ini"))
        command.upgrade(alembic_cfg, "head")
    finally:
        settings.database_url = prev_db_url

    engine = build_engine(test_url)
    raw_sql = SEED_SQL_PATH.read_text(encoding="utf-8")
    with engine.connect() as conn:
        raw_conn = conn.connection
        with raw_conn.cursor() as cur:
            cur.execute(raw_sql)
        raw_conn.commit()
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def client(test_engine: Engine) -> Generator[TestClient, None, None]:
    """Isolate every test inside a rolled-back outer transaction (SAVEPOINT per commit)."""
    previous_rate_limit = settings.rate_limit_enabled
    settings.rate_limit_enabled = False

    connection = test_engine.connect()
    outer_tx = connection.begin()
    session = Session(
        bind=connection,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    app = create_app(database_url=_resolve_test_db_url())

    def _override_get_db() -> Generator[Session, None, None]:
        yield session

    app.dependency_overrides[get_db] = _override_get_db
    app.state.test_engine = test_engine

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        session.close()
        outer_tx.rollback()
        connection.close()
        settings.rate_limit_enabled = previous_rate_limit


def _login_headers(client: TestClient, email: str, password: str = SEED_PASSWORD) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/token",
        data={"username": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _assert_error_envelope(response: Any, expected_code: str) -> dict[str, Any]:
    body = response.json()
    assert body["code"] == expected_code
    assert isinstance(body["message"], str) and body["message"]
    assert isinstance(body["details"], list)
    assert body["request_id"] == response.headers.get("x-request-id")
    return body


def test_health_and_request_id_header(client: TestClient) -> None:
    response = client.get("/health", headers={"X-Request-ID": "trace-health-001"})
    assert response.status_code == 200
    assert response.headers.get("x-request-id") == "trace-health-001"
    assert "x-process-time-ms" in response.headers
    assert response.json()["status"] == "ok"


def test_auth_register_login_refresh_and_unified_401(client: TestClient) -> None:
    # Weak password -> 422 with unified error format
    weak = client.post(
        "/api/v1/auth/register",
        json={"email": "weak@edu.ektu.kz", "full_name": "Тест", "password": "onlyletters"},
    )
    assert weak.status_code == 422
    _assert_error_envelope(weak, "VALIDATION_ERROR")

    # Valid registration -> 201, role='member', no password_hash
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.reader@edu.ektu.kz",
            "full_name": "Новый Читатель",
            "password": "Pass1234",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["role"] == "member"
    assert "password_hash" not in reg.json()

    # Duplicate email -> 409
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "NEW.READER@edu.ektu.kz", "full_name": "Дубль", "password": "Pass1234"},
    )
    assert dup.status_code == 409
    _assert_error_envelope(dup, "CONFLICT")

    # Identical 401 message for missing email vs wrong password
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
    assert _assert_error_envelope(bad_email, "UNAUTHORIZED")["message"] == (
        _assert_error_envelope(bad_pass, "UNAUTHORIZED")["message"]
    )

    # Valid login + minimal JWT claims + /me + /refresh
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

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {pair['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "new.reader@edu.ektu.kz"

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": pair["refresh_token"]})
    assert refreshed.status_code == 200
    assert "access_token" in refreshed.json()


def test_books_crud_401_403_201_200_204_and_author_name(client: TestClient) -> None:
    member_h = _login_headers(client, MEMBER_EMAIL)
    librarian_h = _login_headers(client, LIBRARIAN_EMAIL)
    payload = {
        "title": "Интеграционный тест PostgreSQL",
        "author_id": 1,
        "isbn": "978-5-4461-7777-9",
        "genre": "programming",
        "year": 2024,
        "pages": 320,
        "total_copies": 3,
        "available_copies": 3,
        "description": "Проверка полного цикла CRUD через FastAPI.",
    }

    # 401 guest, 403 member, 201 librarian
    assert client.post("/api/v1/books", json=payload).status_code == 401
    forbidden = client.post("/api/v1/books", json=payload, headers=member_h)
    assert forbidden.status_code == 403
    _assert_error_envelope(forbidden, "FORBIDDEN")

    created = client.post("/api/v1/books", json=payload, headers=librarian_h)
    assert created.status_code == 201
    book = created.json()
    assert book["author_name"] == "Роберт К. Мартин"
    book_id = book["id"]

    # PATCH -> 200, DELETE -> 204, missing -> 404
    patched = client.patch(
        f"/api/v1/books/{book_id}",
        json={"pages": 350},
        headers=librarian_h,
    )
    assert patched.status_code == 200
    assert patched.json()["pages"] == 350

    deleted = client.delete(f"/api/v1/books/{book_id}", headers=librarian_h)
    assert deleted.status_code == 204
    assert deleted.content == b""

    missing = client.get(f"/api/v1/books/{book_id}")
    assert missing.status_code == 404
    _assert_error_envelope(missing, "NOT_FOUND")


def test_books_duplicate_isbn_409_and_validation_422(client: TestClient) -> None:
    librarian_h = _login_headers(client, LIBRARIAN_EMAIL)
    dup = client.post(
        "/api/v1/books",
        json={
            "title": "Дубликат ISBN",
            "author_id": 1,
            "isbn": "978-5-4461-0960-9",
            "genre": "programming",
            "year": 2020,
            "pages": 200,
            "total_copies": 2,
            "available_copies": 2,
        },
        headers=librarian_h,
    )
    assert dup.status_code == 409
    _assert_error_envelope(dup, "CONFLICT")

    bad_copies = client.post(
        "/api/v1/books",
        json={
            "title": "Неверные экземпляры",
            "author_id": 1,
            "isbn": "978-5-4461-8889-1",
            "genre": "programming",
            "year": 2020,
            "pages": 200,
            "total_copies": 2,
            "available_copies": 5,
        },
        headers=librarian_h,
    )
    assert bad_copies.status_code == 422
    _assert_error_envelope(bad_copies, "VALIDATION_ERROR")


def test_idor_foreign_loan_returns_404_not_403(client: TestClient) -> None:
    member1_h = _login_headers(client, MEMBER_EMAIL)
    librarian_h = _login_headers(client, LIBRARIAN_EMAIL)

    assert client.get("/api/v1/loans/1", headers=member1_h).status_code == 200
    foreign = client.get("/api/v1/loans/2", headers=member1_h)
    assert foreign.status_code == 404
    _assert_error_envelope(foreign, "NOT_FOUND")
    assert client.get("/api/v1/loans/2", headers=librarian_h).status_code == 200


def test_transactional_loan_issue_conflict_409_and_return(client: TestClient) -> None:
    member_h = _login_headers(client, MEMBER_NO_LOANS_EMAIL)
    librarian_h = _login_headers(client, LIBRARIAN_EMAIL)

    # Book #5 has available_copies=1 -> first borrow succeeds (201)
    first = client.post("/api/v1/loans", json={"book_id": 5}, headers=member_h)
    assert first.status_code == 201
    loan = first.json()
    assert loan["book_title"] == "Быстрая разработка программ (PPP)"
    assert client.get("/api/v1/books/5").json()["available_copies"] == 0

    # Second borrow when available_copies == 0 -> 409 Conflict (core business rule)
    conflict = client.post("/api/v1/loans", json={"book_id": 5, "user_id": 10}, headers=librarian_h)
    assert conflict.status_code == 409
    _assert_error_envelope(conflict, "CONFLICT")

    # Return restores available_copies to 1
    returned = client.patch(f"/api/v1/loans/{loan['id']}", headers=member_h)
    assert returned.status_code == 200
    assert returned.json()["status"] == "returned"
    assert client.get("/api/v1/books/5").json()["available_copies"] == 1


def test_authors_list_and_nested_books(client: TestClient) -> None:
    authors = client.get("/api/v1/authors", params={"size": 10})
    assert authors.status_code == 200
    assert authors.json()["total"] == 5

    nested = client.get("/api/v1/authors/1/books")
    assert nested.status_code == 200
    assert nested.json()["total"] == 6
    assert client.get("/api/v1/authors/9999/books").status_code == 404


def test_list_books_no_n_plus_1_and_overdue_view(client: TestClient) -> None:
    queries: list[str] = []

    def _capture_sql(
        _conn: Any, _cur: Any, stmt: str, _params: Any, _ctx: Any, _many: bool
    ) -> None:
        if stmt.lstrip().upper().startswith("SELECT"):
            queries.append(stmt)

    engine: Engine = client.app.state.test_engine  # type: ignore[union-attr]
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
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = client.options(
        "/api/v1/books",
        headers={"Origin": "https://evil.example.com", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in blocked.headers


def test_login_rate_limit_triggers_429(test_engine: Engine) -> None:
    prev_enabled = settings.rate_limit_enabled
    prev_auth_max = settings.auth_rate_limit_max_requests
    settings.rate_limit_enabled = True
    settings.auth_rate_limit_max_requests = 5
    try:
        app = create_app(database_url=_resolve_test_db_url())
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
            _assert_error_envelope(blocked, "RATE_LIMIT_EXCEEDED")
    finally:
        settings.rate_limit_enabled = prev_enabled
        settings.auth_rate_limit_max_requests = prev_auth_max
