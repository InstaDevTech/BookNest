-- BookNest — 12 аналитических и прикладных SQL-запросов (Лабораторная работа 8 · Часть A)

-- 1. Каталог книг с автором, списком жанров (агрегация M:N) и числом выдач
SELECT
    b.id,
    b.title,
    a.full_name AS author,
    b.year,
    b.available_copies,
    b.total_copies,
    STRING_AGG(DISTINCT g.name, ', ' ORDER BY g.name) AS genres,
    COUNT(DISTINCT l.id) AS total_loans
FROM books b
JOIN authors a ON a.id = b.author_id
LEFT JOIN book_genres bg ON bg.book_id = b.id
LEFT JOIN genres g ON g.id = bg.genre_id
LEFT JOIN loans l ON l.book_id = b.id
GROUP BY b.id, a.full_name
ORDER BY b.id
LIMIT 10;

-- 2. Просроченные выдачи с читателем, контактом из профиля и количеством дней просрочки
SELECT
    l.id AS loan_id,
    b.title AS book_title,
    u.full_name AS reader_name,
    u.email,
    p.student_card_no,
    l.due_date,
    (CURRENT_DATE - l.due_date) AS days_overdue
FROM loans l
JOIN books b ON b.id = l.book_id
JOIN users u ON u.id = l.user_id
JOIN profiles p ON p.user_id = u.id
WHERE l.returned_at IS NULL
  AND l.due_date < CURRENT_DATE
ORDER BY days_overdue DESC, l.id;

-- 3. Топ авторов по количеству выдач их книг
SELECT
    a.id,
    a.full_name,
    a.country,
    COUNT(DISTINCT b.id) AS books_count,
    COUNT(l.id) AS loans_count
FROM authors a
LEFT JOIN books b ON b.author_id = a.id
LEFT JOIN loans l ON l.book_id = b.id
GROUP BY a.id
ORDER BY loans_count DESC, a.full_name;

-- 4. Читатели без единой выдачи (LEFT JOIN + IS NULL)
SELECT
    u.id,
    u.full_name,
    u.email,
    u.role,
    p.faculty,
    p.student_card_no
FROM users u
JOIN profiles p ON p.user_id = u.id
LEFT JOIN loans l ON l.user_id = u.id
WHERE l.id IS NULL
ORDER BY u.id;

-- 5. Статистика по жанрам: число книг, сумма экземпляров и средний объём в страницах
SELECT
    g.slug,
    g.name,
    COUNT(DISTINCT bg.book_id) AS books_count,
    COALESCE(SUM(b.total_copies), 0) AS total_copies,
    COALESCE(SUM(b.available_copies), 0) AS available_copies,
    ROUND(AVG(b.pages), 1) AS avg_pages
FROM genres g
LEFT JOIN book_genres bg ON bg.genre_id = g.id
LEFT JOIN books b ON b.id = bg.book_id
GROUP BY g.id
ORDER BY books_count DESC, g.name;

-- 6. Пагинация каталога со стабильной сортировкой (страница 2, по 5 книг, сначала новые)
SELECT
    b.id,
    b.title,
    a.full_name AS author,
    b.year,
    b.available_copies
FROM books b
JOIN authors a ON a.id = b.author_id
WHERE b.available_copies > 0
ORDER BY b.year DESC, b.title ASC, b.id ASC
LIMIT 5 OFFSET 5;

-- 7. Поиск книг по подстроке названия и фильтру жанра (M:N)
SELECT
    b.id,
    b.title,
    a.full_name AS author,
    b.year
FROM books b
JOIN authors a ON a.id = b.author_id
JOIN book_genres bg ON bg.book_id = b.id
JOIN genres g ON g.id = bg.genre_id
WHERE g.slug = 'architecture'
  AND b.title ILIKE '%паттерн%'
ORDER BY b.year DESC, b.id;

-- 8. Книги, относящиеся более чем к одному жанру (HAVING)
SELECT
    b.id,
    b.title,
    COUNT(bg.genre_id) AS genres_count
FROM books b
JOIN book_genres bg ON bg.book_id = b.id
GROUP BY b.id
HAVING COUNT(bg.genre_id) > 1
ORDER BY genres_count DESC, b.id;

-- 9. Активность читателей: всего выдач, активных, просроченных и возвращённых (FILTER)
SELECT
    u.id,
    u.full_name,
    COUNT(l.id) AS total_loans,
    COUNT(l.id) FILTER (WHERE l.status = 'active') AS active_loans,
    COUNT(l.id) FILTER (WHERE l.returned_at IS NULL AND l.due_date < CURRENT_DATE) AS overdue_loans,
    COUNT(l.id) FILTER (WHERE l.status = 'returned') AS returned_loans
FROM users u
LEFT JOIN loans l ON l.user_id = u.id
GROUP BY u.id
ORDER BY total_loans DESC, u.id;

-- 10. Самые востребованные книги с долей занятых экземпляров (%)
SELECT
    b.id,
    b.title,
    b.total_copies,
    b.available_copies,
    (b.total_copies - b.available_copies) AS checked_out,
    ROUND(100.0 * (b.total_copies - b.available_copies) / b.total_copies, 1) AS utilization_pct
FROM books b
WHERE b.available_copies < b.total_copies
ORDER BY utilization_pct DESC, b.id;

-- 11. Последние 5 выдач по времени с деталями книги и читателя
SELECT
    l.id,
    b.title,
    u.full_name AS reader,
    l.borrowed_at::date AS borrowed_date,
    l.due_date,
    l.status
FROM loans l
JOIN books b ON b.id = l.book_id
JOIN users u ON u.id = l.user_id
ORDER BY l.borrowed_at DESC, l.id DESC
LIMIT 5;

-- 12. Ранжирование книг внутри каждого автора по году издания (оконная функция)
SELECT
    a.full_name AS author,
    b.title,
    b.year,
    ROW_NUMBER() OVER (PARTITION BY a.id ORDER BY b.year DESC, b.id) AS rank_in_author
FROM books b
JOIN authors a ON a.id = b.author_id
ORDER BY a.id, rank_in_author
LIMIT 15;
