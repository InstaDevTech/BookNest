# BookNest — Реляционная база данных PostgreSQL (ЛР 8 · Часть A)

## 1. ER-диаграмма (7 таблиц, 3NF)

Реализованы все три типа связей:
- **1:N** — `authors -> books`, `books -> loans`, `users -> loans`;
- **M:N** — `books <-> genres` через таблицу-связку `book_genres` с составным первичным ключом `(book_id, genre_id)`;
- **1:1** — `users <-> profiles` через `UNIQUE` внешний ключ `profiles.user_id`.

```mermaid
erDiagram
    authors ||--o{ books : "writes (1:N, RESTRICT)"
    books ||--o{ book_genres : "has (1:N, CASCADE)"
    genres ||--o{ book_genres : "categorizes (1:N, RESTRICT)"
    users ||--|| profiles : "owns (1:1, CASCADE)"
    books ||--o{ loans : "borrowed_in (1:N, RESTRICT)"
    users ||--o{ loans : "borrows (1:N, RESTRICT)"

    authors {
        int id PK
        varchar full_name
        varchar country
        smallint birth_year
        smallint death_year
        text bio
        timestamptz created_at
        timestamptz updated_at
    }

    genres {
        int id PK
        varchar slug UK
        varchar name UK
        text description
    }

    books {
        int id PK
        varchar title
        int author_id FK
        varchar isbn UK
        smallint year
        int pages
        int total_copies
        int available_copies
        text description
        timestamptz created_at
        timestamptz updated_at
    }

    book_genres {
        int book_id PK, FK
        int genre_id PK, FK
        boolean is_primary
    }

    users {
        int id PK
        varchar email UK
        varchar full_name
        varchar role
        boolean is_active
        timestamptz created_at
    }

    profiles {
        int id PK
        int user_id FK, UK
        varchar phone
        varchar faculty
        varchar student_card_no UK
        text bio
    }

    loans {
        int id PK
        int book_id FK
        int user_id FK
        timestamptz borrowed_at
        date due_date
        timestamptz returned_at
        varchar status
    }
```

## 2. Описание таблиц и нормализация (3NF)

- Все атрибуты атомарны (нет списков жанров через запятую — используется связка `book_genres`).
- Нет частичных и транзитивных зависимостей: данные автора хранятся только в `authors`, описание жанра — только в `genres`, контактные данные читателя — в 1:1 таблице `profiles`.
- Схема содержит **18 именованных ограничений целостности** (`PRIMARY KEY`, `UNIQUE`, `CHECK`, `FOREIGN KEY`).

### Политика `ON DELETE` для внешних ключей

| Связь | Внешний ключ | Поведение `ON DELETE` | Обоснование |
|---|---|---|---|
| `books -> authors` | `fk_books_author` | `RESTRICT` | Нельзя удалить автора, пока в каталоге есть его книги (контракт API: `409 Conflict`). |
| `book_genres -> books` | `fk_book_genres_book` | `CASCADE` | Теги жанров книги не имеют смысла без самой книги и удаляются автоматически. |
| `book_genres -> genres` | `fk_book_genres_genre` | `RESTRICT` | Нельзя удалить жанр, пока на него ссылаются книги. |
| `profiles -> users` | `fk_profiles_user` | `CASCADE` | Профиль (1:1) принадлежит конкретному пользователю и удаляется вместе с ним. |
| `loans -> books` | `fk_loans_book` | `RESTRICT` | История выдач книги защищена от случайного удаления записи книги. |
| `loans -> users` | `fk_loans_user` | `RESTRICT` | Нельзя удалить пользователя, пока в базе есть история его выдач. |

## 3. Порядок запуска

```powershell
# 1. Скопировать .env.example -> .env и поднять PostgreSQL 16
Copy-Item .env.example .env
docker compose up -d

# 2. Создать схему (DDL + индексы)
Get-Content db\schema.sql -Raw -Encoding UTF8 | docker exec -i booknest_postgres psql -v ON_ERROR_STOP=1 -U booknest -d booknest

# 3. Наполнить тестовыми данными (5 авторов, 5 жанров, 30 книг, 10 пользователей, 20 выдач)
Get-Content db\seed.sql -Raw -Encoding UTF8 | docker exec -i booknest_postgres psql -v ON_ERROR_STOP=1 -U booknest -d booknest

# 4. Выполнить 12 SQL-запросов
Get-Content db\queries.sql -Raw -Encoding UTF8 | docker exec -i booknest_postgres psql -v ON_ERROR_STOP=1 -U booknest -d booknest
```

## 4. Проверка ограничений целостности (заведомо некорректные операции)

1. **Нарушение `CHECK` (`available_copies > total_copies`):**
   ```sql
   INSERT INTO books (title, author_id, isbn, year, pages, total_copies, available_copies)
   VALUES ('Bad Copies', 1, '978-0-0000-0001-1', 2024, 100, 2, 5);
   ```
   ```text
   ERROR:  new row for relation "books" violates check constraint "ck_books_available_copies"
   DETAIL:  Failing row contains (31, Bad Copies, 1, 978-0-0000-0001-1, 2024, 100, 2, 5, ...).
   ```

2. **Нарушение `UNIQUE` (дубликат ISBN):**
   ```sql
   INSERT INTO books (title, author_id, isbn, year, pages, total_copies, available_copies)
   VALUES ('Dup ISBN', 1, '978-5-4461-0960-9', 2024, 100, 2, 2);
   ```
   ```text
   ERROR:  duplicate key value violates unique constraint "uq_books_isbn"
   DETAIL:  Key (isbn)=(978-5-4461-0960-9) already exists.
   ```

3. **Нарушение `FOREIGN KEY ... ON DELETE RESTRICT` (удаление автора с книгами):**
   ```sql
   DELETE FROM authors WHERE id = 1;
   ```
   ```text
   ERROR:  update or delete on table "authors" violates foreign key constraint "fk_books_author" on table "books"
   DETAIL:  Key (id)=(1) is still referenced from table "books".
   ```

4. **Нарушение 1:1 `UNIQUE` (`profiles.user_id`):**
   ```sql
   INSERT INTO profiles (user_id, student_card_no) VALUES (1, 'STU-DUP-999');
   ```
   ```text
   ERROR:  duplicate key value violates unique constraint "uq_profiles_user_id"
   DETAIL:  Key (user_id)=(1) already exists.
   ```

## 5. Индексы и планы `EXPLAIN (ANALYZE, BUFFERS)` до и после

Замер выполнен в PostgreSQL 16 внутри откатываемой транзакции на реалистичном объёме (**10 000 книг** и **20 000 выдач**, из которых ~5% не возвращены).

### Индекс 1: `ix_books_author_year ON books (author_id, year DESC)`
- **Зачем нужен:** ускоряет частый запрос `GET /api/v1/authors/{id}/books?sort=-year` — убирает полное сканирование таблицы и дополнительную сортировку (`Sort`), читая строки сразу в нужном порядке.
- **Запрос:** `SELECT id, title, year FROM books WHERE author_id = (SELECT max(id) FROM authors) ORDER BY year DESC LIMIT 10;`

**До создания индекса** (`Seq Scan` + `Sort`, 271 буферная страница, **0.677 ms**):
```text
Limit  (cost=395.60..395.62 rows=10 width=22) (actual time=0.639..0.641 rows=10 loops=1)
  Buffers: shared hit=271
  ->  Sort  (cost=394.43..394.56 rows=49 width=22) (actual time=0.639..0.639 rows=10 loops=1)
        Sort Key: books.year DESC
        Sort Method: top-N heapsort  Memory: 26kB
        ->  Seq Scan on books  (cost=0.00..393.38 rows=49 width=22) (actual time=0.158..0.622 rows=50 loops=1)
              Filter: (author_id = $1)
              Rows Removed by Filter: 9980
Execution Time: 0.677 ms
```

**После создания индекса** (`Index Scan using ix_books_author_year`, без `Sort`, 15 страниц, **0.104 ms** — ускорение **~6.5×**):
```text
Limit  (cost=1.45..39.15 rows=10 width=22) (actual time=0.059..0.068 rows=10 loops=1)
  Buffers: shared hit=13 read=2
  ->  Index Scan using ix_books_author_year on books  (cost=0.29..185.03 rows=49 width=22) (actual time=0.057..0.065 rows=10 loops=1)
        Index Cond: (author_id = $1)
Execution Time: 0.104 ms
```

### Индекс 2: `ix_loans_active_due_date ON loans (due_date) WHERE returned_at IS NULL`
- **Зачем нужен:** частичный индекс хранит только невозвращённые выдачи (малую долю истории), ускоряя поиск просрочек и представление `v_overdue_loans` без сканирования архивных возвращённых записей.
- **Запрос:** `SELECT id, book_id, user_id, due_date FROM loans WHERE returned_at IS NULL AND due_date < CURRENT_DATE ORDER BY due_date ASC LIMIT 20;`

**До создания индекса** (`Seq Scan` + `Sort`, 205 буферных страниц, **0.964 ms**):
```text
Limit  (cost=532.02..532.07 rows=20 width=16) (actual time=0.939..0.941 rows=20 loops=1)
  Buffers: shared hit=205
  ->  Sort  (cost=532.02..534.53 rows=1004 width=16) (actual time=0.939..0.940 rows=20 loops=1)
        Sort Key: due_date
        Sort Method: top-N heapsort  Memory: 26kB
        ->  Seq Scan on loans  (cost=0.00..505.30 rows=1004 width=16) (actual time=0.005..0.842 rows=993 loops=1)
              Filter: ((returned_at IS NULL) AND (due_date < CURRENT_DATE))
              Rows Removed by Filter: 19027
Execution Time: 0.964 ms
```

**После создания индекса** (`Index Scan using ix_loans_active_due_date`, без `Sort`, 22 страницы, **0.055 ms** — ускорение **~17.5×**):
```text
Limit  (cost=0.28..17.28 rows=20 width=16) (actual time=0.029..0.042 rows=20 loops=1)
  Buffers: shared hit=20 read=2
  ->  Index Scan using ix_loans_active_due_date on loans  (cost=0.28..853.78 rows=1004 width=16) (actual time=0.029..0.040 rows=20 loops=1)
        Index Cond: (due_date < CURRENT_DATE)
Execution Time: 0.055 ms
```

## 6. Часть B: SQLAlchemy, Alembic и устранение N+1

### Воспроизведение схемы с нуля через Alembic

```powershell
# Полная очистка и пересоздание схемы из миграций (без Base.metadata.create_all)
"DROP SCHEMA public CASCADE; CREATE SCHEMA public;" | docker exec -i booknest_postgres psql -v ON_ERROR_STOP=1 -U booknest -d booknest
.\.venv\Scripts\alembic.exe upgrade head

# Проверка обратимости второй миграции (v_overdue_loans VIEW)
.\.venv\Scripts\alembic.exe downgrade -1
.\.venv\Scripts\alembic.exe upgrade head

# Наполнение тестовыми данными
Get-Content db\seed.sql -Raw -Encoding UTF8 | docker exec -i booknest_postgres psql -v ON_ERROR_STOP=1 -U booknest -d booknest
```

### Логи SQL до и после устранения N+1 (`GET /api/v1/books?size=30`)

**До (`lazy` загрузка, 30 книг → 41 SQL-запрос):**
```sql
-- 1. Основной запрос книг
SELECT books.id, books.title, books.author_id, ... FROM books ORDER BY books.id;
-- 2..41. Отдельные запросы на каждую книгу/автора/жанр (N+1)
SELECT book_genres.book_id, book_genres.genre_id, ... FROM book_genres WHERE %(param_1)s = book_genres.book_id;
SELECT genres.id, genres.slug, genres.name, ... FROM genres WHERE genres.id = %(pk_1)s;
SELECT authors.id, authors.full_name, ... FROM authors WHERE authors.id = %(pk_1)s;
-- ... ещё 36 запросов
```

**После (`selectinload(Book.genre_links).selectinload(BookGenreLink.genre)` + `selectinload(Book.author)`, 30 книг → 4 SQL-запроса, `O(1)`):**
```sql
-- 1. Основной запрос книг (с пагинацией и сортировкой в БД)
SELECT books.id, books.title, books.author_id, ... FROM books ORDER BY books.id;
-- 2. Батч-загрузка авторов через IN (...)
SELECT authors.id, authors.full_name, ... FROM authors WHERE authors.id IN (...);
-- 3. Батч-загрузка связок book_genres через IN (...)
SELECT book_genres.book_id, book_genres.genre_id, ... FROM book_genres WHERE book_genres.book_id IN (...);
-- 4. Батч-загрузка жанров через IN (...)
SELECT genres.id, genres.slug, genres.name, ... FROM genres WHERE genres.id IN (...);
```
