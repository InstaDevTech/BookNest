# BookNest — Full-Stack приложение книжного клуба

Полноценное клиент-серверное приложение **BookNest** (React + TypeScript + FastAPI + PostgreSQL + SQLAlchemy + Alembic + JWT).

## 1. Стек технологий

- **Frontend:** React 19, TypeScript (strict), Vite 8 (dev-proxy `/api` → backend), React Router 7, React Hook Form + Zod, Vitest + React Testing Library.
- **Backend:** Python 3.12, FastAPI, Pydantic v2 (`pydantic-settings`), SQLAlchemy 2.0, Alembic, `psycopg` v3, `passlib[bcrypt]`, PyJWT (`HS256`), `pytest`, `ruff`.
- **База данных:** PostgreSQL 16 (`docker-compose.yml`), отдельная тестовая БД `booknest_test` с изоляцией каждого теста транзакцией (`SAVEPOINT` + `ROLLBACK`).

## 2. Схема БД

Реляционная схема в 3NF (7 таблиц + 1 SQL-представление, подробная ER-диаграмма и планы `EXPLAIN ANALYZE` — в [`db/README.md`](db/README.md)):

- `authors` (1:N → `books`)
- `genres` ↔ `book_genres` (M:N с составным ключом `(book_id, genre_id)`) ↔ `books`
- `users` (1:1 → `profiles` через `UNIQUE FK user_id`, роли `member` / `librarian`, `password_hash` в `bcrypt`)
- `loans` (1:N от `books` и `users`; транзакционная выдача через `SELECT ... FOR UPDATE` с кодом `409 Conflict` при отсутствии экземпляров)
- `v_overdue_loans` — SQL-представление (VIEW) для отчёта по просроченным выдачам (`GET /api/v1/loans/overdue`).

Схема поднимается исключительно миграциями Alembic (`alembic/versions/0001`–`0003`); `Base.metadata.create_all()` не используется.

## 3. Переменные окружения

Скопируйте `.env.example` в `.env` (файл `.env` в `.gitignore` и не хранится в репозитории):

| Переменная | Назначение | Пример |
|---|---|---|
| `POSTGRES_DB` / `POSTGRES_TEST_DB` | Рабочая и тестовая базы PostgreSQL | `booknest` / `booknest_test` |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_PORT` | Учётные данные контейнера PostgreSQL | `booknest` / `booknest_dev` / `5432` |
| `BOOKNEST_DATABASE_URL` | Строка подключения рабочей БД (SQLAlchemy / Alembic) | `postgresql+psycopg://booknest:booknest_dev@localhost:5432/booknest` |
| `BOOKNEST_TEST_DATABASE_URL` | Отдельная тестовая БД для `pytest` | `postgresql+psycopg://booknest:booknest_dev@localhost:5432/booknest_test` |
| `BOOKNEST_SQL_ECHO` | Логирование SQL-запросов SQLAlchemy | `false` |
| `SECRET_KEY` | Секретный ключ подписи JWT (минимум 32 символа, без значения по умолчанию) | `python -c "import secrets; print(secrets.token_hex(32))"` |
| `BOOKNEST_ACCESS_TOKEN_EXPIRE_MINUTES` | Срок жизни access-токена (мин.) | `20` |
| `BOOKNEST_REFRESH_TOKEN_EXPIRE_DAYS` | Срок жизни refresh-токена (дн.) | `7` |
| `BOOKNEST_CORS_ORIGINS` | Явный список разрешённых источников CORS | `["http://localhost:5173","http://127.0.0.1:5173"]` |
| `VITE_API_PROXY_TARGET` | Адрес backend для Vite dev-proxy | `http://127.0.0.1:8000` |
| `VITE_API_BASE_URL` | Базовый URL клиента (пустая строка = относительный путь через proxy) | *(пусто)* |

## 4. Запуск проекта

```powershell
# 1. Настроить окружение и запустить PostgreSQL 16
Copy-Item .env.example .env
docker compose up -d

# 2. Установить зависимости Python и применить миграции + тестовые данные
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
Get-Content db\seed.sql -Raw -Encoding UTF8 | docker exec -i booknest_postgres psql -v ON_ERROR_STOP=1 -U booknest -d booknest

# 3. Запустить FastAPI backend (терминал 1)
uvicorn app.main:app --reload

# 4. Установить зависимости клиента и запустить Vite dev-сервер (терминал 2)
npm install
npm run dev
```

После запуска:
- **Клиент (React):** `http://localhost:5173`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **Тестовые аккаунты (пароль `BookNest123`):**
  - читатель (`member`): `ivan.petrov@edu.ektu.kz`
  - библиотекарь (`librarian`): `maria.novikova@edu.ektu.kz`

## 5. Запуск тестов и проверок

```powershell
# Создать отдельную тестовую БД (один раз)
"SELECT 'CREATE DATABASE booknest_test' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'booknest_test')\gexec" | docker exec -i booknest_postgres psql -U booknest -d postgres

# Backend-тесты (10 тестов в изолированных транзакциях на booknest_test) и линтер
pytest -q
ruff check .

# Frontend-тесты (Vitest + React Testing Library), линтер и сборка
npx vitest run
npm run lint
npm run build
```
