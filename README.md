# BookNest — Лабораторная работа 7: Backend на FastAPI (REST API и CRUD)

Серверная часть университетского книжного клуба **BookNest** на FastAPI для двух ресурсов — **книги** (`/api/v1/books`) и **авторы** (`/api/v1/authors`) — с полным CRUD, фильтрацией, многополевой сортировкой, пагинацией и автогенерируемой документацией OpenAPI / Swagger UI.

## Структура проекта

```text
app/
├── main.py                  # Точка входа FastAPI (<= 60 строк)
├── config.py                # Конфигурация приложения (pydantic-settings)
├── core/
│   ├── dependencies.py      # Пагинация (PaginationParams), сортировка, провайдеры репозиториев
│   ├── exceptions.py        # Доменные исключения и единый обработчик ошибок (ErrorResponse)
│   └── middleware.py        # Логирование с X-Process-Time-Ms + rate limiting (in-memory)
├── schemas/
│   ├── common.py            # PaginatedResponse, ErrorResponse, HealthResponse
│   ├── book.py              # BookCreate, BookUpdate, BookRead + валидаторы ISBN и copies
│   └── author.py            # AuthorCreate, AuthorUpdate, AuthorRead + валидаторы имени и лет жизни
├── repositories/
│   ├── book_repository.py   # Хранилище книг в памяти с автогенерацией ID и seed-данными
│   └── author_repository.py # Хранилище авторов в памяти с автогенерацией ID и seed-данными
└── routers/
    ├── health.py            # GET /health
    ├── books.py             # CRUD для /api/v1/books
    └── authors.py           # CRUD для /api/v1/authors + GET /api/v1/authors/{id}/books
docs/
├── api-design.md            # Спецификация эндпоинтов и контрактов
└── lab7/
    └── requests.http        # Коллекция HTTP-запросов (200, 201, 204, 404, 409, 422)
tests/
└── test_api.py              # Автотесты pytest (FastAPI TestClient)
openapi.json                 # Экспортированная OpenAPI 3.1 спецификация
pyproject.toml               # Конфигурация ruff и pytest
requirements.txt             # Зафиксированные версии зависимостей
```

## Запуск проекта

```powershell
# 1. Создать .env из шаблона и запустить PostgreSQL 16 в Docker
Copy-Item .env.example .env
docker compose up -d

# 2. Создать виртуальное окружение и установить зависимости
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Применить миграции Alembic и наполнить БД тестовыми данными
alembic upgrade head
Get-Content db\seed.sql -Raw -Encoding UTF8 | docker exec -i booknest_postgres psql -v ON_ERROR_STOP=1 -U booknest -d booknest

# 4. Запустить FastAPI
uvicorn app.main:app --reload
```

После запуска доступны:
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **OpenAPI JSON:** `http://127.0.0.1:8000/openapi.json`
- **Health Check:** `http://127.0.0.1:8000/health`

## Проверка качества (тесты, линтер, экспорт OpenAPI)

```bash
# Запуск автотестов (проверяют 200, 201, 204, 404, 409, 422, 429)
pytest -v

# Проверка линтером ruff
ruff check .

# Перегенерация openapi.json
python -c "import json; from app.main import app; open('openapi.json', 'w', encoding='utf-8').write(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + '\n')"
```

## Ключевые архитектурные решения (к защите)

1. **Зачем разделять схемы на `Create`, `Update`, `Read`?**
   - `Create` требует все обязательные поля и запрещает передачу `id`/`created_at`.
   - `Update` делает все поля опциональными, чтобы `PATCH` обновлял только явно переданные поля (`model_dump(exclude_unset=True)`).
   - `Read` описывает публичный контракт ответа и через `response_model` гарантированно скрывает служебные поля хранилища (`internal_shelf_note`, `internal_audit_tag`).
2. **Почему хранилище передаётся через `Depends`?**
   - Репозитории хранятся в `app.state` и инжектятся через `get_book_repository` / `get_author_repository`, что позволяет легко подменять их в тестах и безболезненно заменить на PostgreSQL в ЛР 8.
3. **Реализованные бонусы:**
   - Многополевая сортировка (`sort=-year,title`) с валидацией допустимых полей;
   - Единый формат ошибок `ErrorResponse` через централизованные обработчики исключений (исключения Python никогда не утекают клиенту);
   - Простое in-memory ограничение частоты изменяющих запросов (`429 Too Many Requests`).
