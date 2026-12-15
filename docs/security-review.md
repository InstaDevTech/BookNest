# Аудит безопасности BookNest (ЛР 9 · W12)

Отчёт по 15 контрольным пунктам безопасности с указанием конкретных файлов и строк кода.

## Чек-лист из 15 пунктов

| № | Категория / Угроза | Статус | Реализация в коде (файл и строки) |
|---|---|---|---|
| 1 | **Хеширование паролей (`bcrypt` через `passlib`)** | ✅ | `app/core/security.py:16`, `app/core/security.py:29-37` — используется `CryptContext(schemes=["bcrypt"])`; исходный пароль никогда не сохраняется в БД. |
| 2 | **Скрытие `password_hash` в ответах API** | ✅ | `app/schemas/auth.py:59-68` (`UserRead`) не содержит поля `password_hash`; все эндпоинты (`app/routers/auth.py:19,76`) используют `response_model=UserRead`. |
| 3 | **Алгоритм и срок жизни JWT (HS256, 20 мин / 7 дней)** | ✅ | `app/config.py:25-27`, `app/core/security.py:45-75` — алгоритм строго `HS256`, `access` живёт 20 минут, `refresh` — 7 дней; проверка `exp`, `iat`, `type` обязательна (`app/core/security.py:80-90`). |
| 4 | **Минимальный payload JWT (нет чувствительных данных)** | ✅ | `app/core/security.py:47-53` — в payload только `sub`, `role`, `iat`, `exp`, `type`. E-mail, имя, телефон и хеш пароля в токен не помещаются. |
| 5 | **Разделение типов токенов (`access` vs `refresh`)** | ✅ | `app/core/security.py:78-90`, `app/core/dependencies.py:98`, `app/services/auth_service.py:66` — `refresh`-токен отклоняется с `401` при попытке доступа к защищённым эндпоинтам, а `access` — на `/auth/refresh`. |
| 6 | **`SECRET_KEY` только из окружения, без значения по умолчанию** | ✅ | `app/config.py:19-24` — `Field(..., min_length=32)` без default; `.env` добавлен в `.gitignore:10` и отсутствует в истории Git; шаблон хранится в `.env.example`. |
| 7 | **Валидация сложности пароля и уникальности e-mail** | ✅ | `app/schemas/auth.py:48-56` — минимум 8 символов, буквы и цифры; `app/services/auth_service.py:30-34` — возврат `409 Conflict` при занятом e-mail. |
| 8 | **Единое сообщение при ошибке входа и защита от перебора (timing + rate limit)** | ✅ | `app/services/auth_service.py:18,52-59` — единое сообщение «Неверный e-mail или пароль» и фиктивная проверка bcrypt (`verify_dummy_password`); `app/core/middleware.py:59-79` — лимит 5 попыток за 5 минут (`429`). |
| 9 | **Защита от повышения привилегий (Mass Assignment)** | ✅ | `app/schemas/auth.py:13-33` (`extra="forbid"`, поля `role`/`is_active` отсутствуют в `UserRegister`); `app/services/auth_service.py:40` — при регистрации сервер принудительно назначает `role="member"`. |
| 10 | **Серверная ролевая авторизация (RBAC: `member` / `librarian`)** | ✅ | `app/core/dependencies.py:106-114` (`require_role`); защищены все изменяющие эндпоинты каталога (`app/routers/books.py:124,160,183`, `app/routers/authors.py:185,209,240`) и отчёт просрочек (`app/routers/loans.py:66`). |
| 11 | **Защита от IDOR (проверка владения объектом → `404`, не `403`)** | ✅ | `app/core/dependencies.py:118-130` (`get_owned_loan`) — при попытке доступа к чужой выдаче (`GET /api/v1/loans/{id}`, `PATCH /api/v1/loans/{id}`) возвращается `404 Not Found`. |
| 12 | **Явная настройка CORS (без `*` с credentials)** | ✅ | `app/config.py:30-33`, `app/main.py:38-45` — `allow_origins` ограничен явным списком (`http://localhost:5173`, `http://127.0.0.1:5173`), проверено автотестом (`tests/test_api.py:254-272`). |
| 13 | **Защита от SQL-инъекций** | ✅ | `app/repositories/*.py` — все запросы строятся через параметризованный SQLAlchemy ORM / `bindparams` (`:limit`, `:offset`), конкатенация пользовательского ввода в SQL отсутствует. |
| 14 | **Изоляция ошибок сервера (нет утечки стектрейсов)** | ✅ | `app/core/exceptions.py:138-150` — централизованный обработчик перехватывает непредвиденные исключения, логирует их на сервере и отдаёт клиенту безопасный `ErrorResponse` (`500`). |
| 15 | **Безопасность клиента (единый перехватчик, редирект при `401`, нет утечки токена)** | ✅ | `src/api/client.ts:165-204` — заголовок `Authorization: Bearer` добавляется в единственном месте и **только** для `BACKEND_API_URL` (не отправляется на `openlibrary.org`); при `401` выполняется попытка refresh или редирект на `/login`; `src/app/RequireAuth.tsx` и `src/app/layout/Header.tsx` скрывают недоступные действия по роли. |

---

## Матрица проверки прав (3 роли × 6 операций)

| Операция | Гость (без токена) | `member` (читатель) | `librarian` (библиотекарь) |
|---|:---:|:---:|:---:|
| `GET /api/v1/books` (чтение каталога) | `200 OK` | `200 OK` | `200 OK` |
| `POST /api/v1/books` (создание книги) | `401 Unauthorized` | `403 Forbidden` | `201 Created` |
| `PATCH /api/v1/books/{id}` (обновление книги) | `401 Unauthorized` | `403 Forbidden` | `200 OK` |
| `DELETE /api/v1/books/{id}` (удаление книги) | `401 Unauthorized` | `403 Forbidden` | `204 No Content` |
| `GET /api/v1/loans/{id}` (чужая выдача, IDOR) | `401 Unauthorized` | `404 Not Found` | `200 OK` |
| `GET /api/v1/loans/overdue` (отчёт просрочек) | `401 Unauthorized` | `403 Forbidden` | `200 OK` |
