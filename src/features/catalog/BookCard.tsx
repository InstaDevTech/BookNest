import { Link } from 'react-router-dom';
import type { SyntheticEvent } from 'react';
import { FALLBACK_COVER } from '../../api/books.js';
import { GENRES } from '../../shared/lib/books.js';
import type { Book } from '../../api/types.js';
import { Badge } from '../../shared/ui/Badge.js';
import { Button } from '../../shared/ui/Button.js';

export interface BookCardProps {
    book: Book;
    isInWishlist: boolean;
    onToggleWishlist: (book: Book) => void;
}

export function BookCard({
    book,
    isInWishlist,
    onToggleWishlist,
}: BookCardProps) {
    const genreLabel = GENRES[book.genre] ?? book.genre;

    const handleImageError = (event: SyntheticEvent<HTMLImageElement>) => {
        const target = event.currentTarget;
        if (!target.src.endsWith(FALLBACK_COVER)) {
            target.src = FALLBACK_COVER;
        }
    };

    return (
        <article className="book-card">
            <figure>
                <img
                    src={book.cover || FALLBACK_COVER}
                    alt={`Обложка книги «${book.title}»`}
                    width={150}
                    height={220}
                    loading="lazy"
                    onError={handleImageError}
                />
            </figure>

            <h3>
                <Link to={`/books/${encodeURIComponent(book.id)}`}>{book.title}</Link>
            </h3>

            <p className="book-card-author">Автор: {book.author}</p>
            <p>Жанр: {genreLabel}</p>
            <p>
                Год: {book.year} · Стр.: {book.pages} · Доступно: {book.availableCopies}/
                {book.totalCopies}
            </p>

            <Badge variant={book.available ? 'success' : 'danger'}>
                {book.available ? 'В наличии' : 'Нет в наличии'}
            </Badge>

            <div className="book-card-actions">
                <Button
                    variant="wishlist"
                    active={isInWishlist}
                    aria-pressed={isInWishlist}
                    onClick={() => onToggleWishlist(book)}
                >
                    {isInWishlist ? '✓ В желаемом' : '♡ Хочу прочитать'}
                </Button>

                <Link className="btn btn-secondary" to={`/books/${encodeURIComponent(book.id)}`}>Подробнее о книге</Link>
            </div>
        </article>
    );
}
