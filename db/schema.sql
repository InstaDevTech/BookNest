-- BookNest — Реляционная схема PostgreSQL (3NF), Лабораторная работа 8 · Часть A
-- 7 таблиц: authors, genres, books, book_genres (M:N), users, profiles (1:1), loans (1:N)

BEGIN;

DROP VIEW IF EXISTS v_overdue_loans;
DROP TABLE IF EXISTS loans CASCADE;
DROP TABLE IF EXISTS book_genres CASCADE;
DROP TABLE IF EXISTS profiles CASCADE;
DROP TABLE IF EXISTS books CASCADE;
DROP TABLE IF EXISTS genres CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS authors CASCADE;

-- 1. Авторы (1:N -> books)
CREATE TABLE authors (
    id          SERIAL PRIMARY KEY,
    full_name   VARCHAR(120) NOT NULL,
    country     VARCHAR(80)  NOT NULL,
    birth_year  SMALLINT     NOT NULL,
    death_year  SMALLINT     NULL,
    bio         TEXT         NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_authors_name_birth UNIQUE (full_name, birth_year),
    CONSTRAINT ck_authors_birth_year CHECK (birth_year BETWEEN 1000 AND 2100),
    CONSTRAINT ck_authors_life_years CHECK (death_year IS NULL OR death_year > birth_year)
);

-- 2. Жанры (M:N <-> books через book_genres)
CREATE TABLE genres (
    id          SERIAL PRIMARY KEY,
    slug        VARCHAR(40) NOT NULL,
    name        VARCHAR(80) NOT NULL,
    description TEXT        NULL,

    CONSTRAINT uq_genres_slug UNIQUE (slug),
    CONSTRAINT uq_genres_name UNIQUE (name)
);

-- 3. Книги (N:1 -> authors, M:N <-> genres, 1:N -> loans)
CREATE TABLE books (
    id               SERIAL PRIMARY KEY,
    title            VARCHAR(200) NOT NULL,
    author_id        INTEGER      NOT NULL,
    isbn             VARCHAR(20)  NOT NULL,
    year             SMALLINT     NOT NULL,
    pages            INTEGER      NOT NULL,
    total_copies     INTEGER      NOT NULL,
    available_copies INTEGER      NOT NULL,
    description      TEXT         NULL,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    -- ON DELETE RESTRICT: нельзя удалить автора, пока в каталоге есть его книги
    CONSTRAINT fk_books_author
        FOREIGN KEY (author_id) REFERENCES authors (id) ON DELETE RESTRICT,
    CONSTRAINT uq_books_isbn UNIQUE (isbn),
    CONSTRAINT ck_books_year CHECK (year BETWEEN 1450 AND 2100),
    CONSTRAINT ck_books_pages CHECK (pages BETWEEN 1 AND 10000),
    CONSTRAINT ck_books_total_copies CHECK (total_copies BETWEEN 1 AND 500),
    CONSTRAINT ck_books_available_copies CHECK (
        available_copies >= 0 AND available_copies <= total_copies
    )
);

-- 4. Связь книг и жанров (M:N с составным первичным ключом)
CREATE TABLE book_genres (
    book_id    INTEGER NOT NULL,
    genre_id   INTEGER NOT NULL,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,

    CONSTRAINT pk_book_genres PRIMARY KEY (book_id, genre_id),
    -- ON DELETE CASCADE: при удалении книги её теги жанров удаляются автоматически
    CONSTRAINT fk_book_genres_book
        FOREIGN KEY (book_id) REFERENCES books (id) ON DELETE CASCADE,
    -- ON DELETE RESTRICT: нельзя удалить жанр, пока к нему привязаны книги
    CONSTRAINT fk_book_genres_genre
        FOREIGN KEY (genre_id) REFERENCES genres (id) ON DELETE RESTRICT
);

-- 5. Пользователи (1:1 -> profiles, 1:N -> loans)
CREATE TABLE users (
    id         SERIAL PRIMARY KEY,
    email      VARCHAR(255) NOT NULL,
    full_name  VARCHAR(120) NOT NULL,
    role       VARCHAR(20)  NOT NULL DEFAULT 'reader',
    is_active  BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_role CHECK (role IN ('reader', 'librarian', 'admin'))
);

-- 6. Профили читателей (строгая связь 1:1 с users через UNIQUE FK user_id)
CREATE TABLE profiles (
    id              SERIAL PRIMARY KEY,
    user_id         INTEGER      NOT NULL,
    phone           VARCHAR(30)  NULL,
    faculty         VARCHAR(120) NULL,
    student_card_no VARCHAR(40)  NOT NULL,
    bio             TEXT         NULL,

    CONSTRAINT uq_profiles_user_id UNIQUE (user_id),
    CONSTRAINT uq_profiles_student_card UNIQUE (student_card_no),
    -- ON DELETE CASCADE: профиль не существует отдельно от пользователя
    CONSTRAINT fk_profiles_user
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

-- 7. Выдачи книг (1:N от books и 1:N от users)
CREATE TABLE loans (
    id          SERIAL PRIMARY KEY,
    book_id     INTEGER     NOT NULL,
    user_id     INTEGER     NOT NULL,
    borrowed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    due_date    DATE        NOT NULL,
    returned_at TIMESTAMPTZ NULL,
    status      VARCHAR(20) NOT NULL DEFAULT 'active',

    -- ON DELETE RESTRICT: сохраняем историю выдач книги
    CONSTRAINT fk_loans_book
        FOREIGN KEY (book_id) REFERENCES books (id) ON DELETE RESTRICT,
    -- ON DELETE RESTRICT: нельзя удалить пользователя с историей выдач
    CONSTRAINT fk_loans_user
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT ck_loans_status CHECK (status IN ('active', 'returned', 'overdue')),
    CONSTRAINT ck_loans_due_after_borrow CHECK (due_date >= borrowed_at::date),
    CONSTRAINT ck_loans_returned_consistency CHECK (
        (status = 'returned' AND returned_at IS NOT NULL)
        OR (status <> 'returned' AND returned_at IS NULL)
    )
);

-- Индексы (обоснование и планы EXPLAIN ANALYZE — в db/README.md)
-- Индекс 1: ускоряет выборку книг автора с сортировкой по году (GET /api/v1/authors/{id}/books?sort=-year)
CREATE INDEX ix_books_author_year ON books (author_id, year DESC);

-- Индекс 2: частичный индекс по активным/просроченным выдачам (ускоряет поиск просрочек и v_overdue_loans)
CREATE INDEX ix_loans_active_due_date ON loans (due_date) WHERE returned_at IS NULL;

COMMIT;
