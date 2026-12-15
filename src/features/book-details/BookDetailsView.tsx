import { useState, type SyntheticEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { deleteBook, FALLBACK_COVER } from '../../api/books.js';
import { ApiError } from '../../api/client.js';
import { issueLoan } from '../../api/loans.js';
import type { UiState } from '../../api/types.js';
import { useAuth } from '../../shared/context/AuthContext.js';
import { Badge } from '../../shared/ui/Badge.js';
import { Button } from '../../shared/ui/Button.js';
import { ErrorBox } from '../../shared/ui/ErrorBox.js';
import { Spinner } from '../../shared/ui/Spinner.js';
import { useBook } from './useBook.js';

export interface BookDetailsViewProps {
    bookId: string;
    isInWishlist: boolean;
    onToggleWishlist: (item: { id: string; title: string; author: string }) => void;
}

export function BookDetailsView({
    bookId,
    isInWishlist,
    onToggleWishlist,
}: BookDetailsViewProps) {
    const navigate = useNavigate();
    const { isAuthenticated, isLibrarian } = useAuth();
    const { data, error, status, reload } = useBook(bookId);
    const [actionMessage, setActionMessage] = useState<string | null>(null);
    const [actionError, setActionError] = useState<string | null>(null);
    const [isBusy, setIsBusy] = useState(false);

    const uiState: UiState = status;
    const book = data?.book ?? null;
    const similar = data?.similar ?? [];

    const handleCoverError = (event: SyntheticEvent<HTMLImageElement>) => {
        const target = event.currentTarget;
        if (!target.src.endsWith(FALLBACK_COVER)) target.src = FALLBACK_COVER;
    };

    const handleBorrow = async () => {
        if (!book) return;
        setActionMessage(null);
        setActionError(null);
        setIsBusy(true);
        try {
            const loan = await issueLoan(Number(book.id));
            setActionMessage(`Книга выдана (выдача #${loan.id}, вернуть до ${loan.due_date}).`);
            reload();
        } catch (err: unknown) {
            setActionError(err instanceof ApiError ? err.message : 'Не удалось оформить выдачу.');
        } finally {
            setIsBusy(false);
        }
    };

    const handleDelete = async () => {
        if (!book) return;
        setActionError(null);
        setIsBusy(true);
        try {
            await deleteBook(book.id);
            navigate('/books', { replace: true });
        } catch (err: unknown) {
            setActionError(err instanceof ApiError ? err.message : 'Не удалось удалить книгу.');
            setIsBusy(false);
        }
    };

    return (
        <div>
            <nav aria-label="Хлебные крошки" className="breadcrumbs">
                <ol>
                    <li>
                        <Link to="/books">Каталог</Link>
                    </li>
                    <li aria-current="page">
                        {uiState === 'success' && book ? book.title : 'Карточка книги'}
                    </li>
                </ol>
            </nav>

            {uiState === 'loading' && <Spinner title="Загружаем карточку книги..." />}
            {uiState === 'error' && (
                <ErrorBox
                    error={error}
                    onRetry={reload}
                    secondaryActionLabel="Вернуться в каталог"
                    onSecondaryAction={() => navigate('/books')}
                />
            )}

            {uiState === 'success' && book && (
                <>
                    {actionMessage && (
                        <div className="content-card" role="status">
                            {actionMessage}{' '}
                            <Link to="/loans">Перейти к выдачам</Link>
                        </div>
                    )}
                    {actionError && (
                        <div className="form-error" role="alert">
                            {actionError}
                        </div>
                    )}

                    <article itemScope itemType="https://schema.org/Book">
                        <div className="book-details-layout">
                            <div className="book-cover-card">
                                <figure>
                                    <img
                                        src={book.cover || FALLBACK_COVER}
                                        alt={book.title}
                                        width={260}
                                        height={380}
                                        onError={handleCoverError}
                                    />
                                </figure>
                            </div>
                            <div className="book-info-card">
                                <section>
                                    <h1>{book.title}</h1>
                                    <dl>
                                        <dt>Автор</dt>
                                        <dd>{book.author}</dd>
                                        <dt>Жанр</dt>
                                        <dd>{book.genreText}</dd>
                                        <dt>Год издания</dt>
                                        <dd>{book.year}</dd>
                                        <dt>Страниц</dt>
                                        <dd>{book.pages}</dd>
                                        <dt>ISBN</dt>
                                        <dd>{book.isbn}</dd>
                                        <dt>Экземпляры</dt>
                                        <dd>
                                            {book.availableCopies} из {book.totalCopies}
                                        </dd>
                                        <dt>Статус</dt>
                                        <dd>
                                            <Badge variant={book.available ? 'success' : 'danger'}>
                                                {book.available ? 'В наличии' : 'Нет в наличии'}
                                            </Badge>
                                        </dd>
                                    </dl>
                                    <div className="book-details-actions">
                                        {isAuthenticated && (
                                            <Button
                                                variant="primary"
                                                disabled={!book.available || isBusy}
                                                onClick={() => void handleBorrow()}
                                            >
                                                {isBusy ? 'Оформляем...' : 'Взять книгу'}
                                            </Button>
                                        )}
                                        <Button
                                            variant="wishlist"
                                            active={isInWishlist}
                                            aria-pressed={isInWishlist}
                                            onClick={() =>
                                                onToggleWishlist({
                                                    id: book.id,
                                                    title: book.title,
                                                    author: book.author,
                                                })
                                            }
                                        >
                                            {isInWishlist ? '✓ В желаемом' : '♡ Хочу прочитать'}
                                        </Button>
                                        <Link className="btn btn-secondary" to="/books">
                                            &larr; В каталог
                                        </Link>
                                        {isLibrarian && (
                                            <>
                                                <Link
                                                    className="btn btn-outline"
                                                    to={`/books/${encodeURIComponent(book.id)}/edit`}
                                                >
                                                    Редактировать
                                                </Link>
                                                <Button
                                                    variant="danger"
                                                    disabled={isBusy}
                                                    onClick={() => void handleDelete()}
                                                >
                                                    Удалить
                                                </Button>
                                            </>
                                        )}
                                    </div>
                                </section>
                            </div>
                        </div>
                        <section className="content-card">
                            <h2>Аннотация к книге</h2>
                            <p>{book.description}</p>
                        </section>
                    </article>

                    {similar.length > 0 && (
                        <aside className="content-card">
                            <h2>Похожие книги по жанру</h2>
                            <div className="similar-books-grid">
                                {similar.map((item) => (
                                    <article key={item.id} className="similar-card">
                                        <figure>
                                            <img
                                                src={item.cover || FALLBACK_COVER}
                                                alt={item.title}
                                                width={180}
                                                height={260}
                                                loading="lazy"
                                                onError={handleCoverError}
                                            />
                                        </figure>
                                        <h3>
                                            <Link to={`/books/${encodeURIComponent(item.id)}`}>
                                                {item.title}
                                            </Link>
                                        </h3>
                                        <p>
                                            {item.author} · {item.year} г.
                                        </p>
                                    </article>
                                ))}
                            </div>
                        </aside>
                    )}
                </>
            )}
        </div>
    );
}
