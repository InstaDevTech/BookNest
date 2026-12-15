import { apiRequest } from './client.js';
import { GENRES } from './genres.js';
import type {
    Author,
    Book,
    BookDetails,
    BookInput,
    GenreFilter,
    GenreKey,
    PaginatedResult,
    SearchBooksResult,
    SortOption,
} from './types.js';

export const PAGE_LIMIT = 12;
export const FALLBACK_COVER = '/images/bookcoverfake.webp';

interface ApiBookRead {
    id: number;
    title: string;
    author_id: number;
    author_name: string;
    isbn: string;
    genre: GenreKey;
    year: number;
    pages: number;
    total_copies: number;
    available_copies: number;
    description: string | null;
}

function mapApiBook(raw: ApiBookRead): Book {
    return {
        id: String(raw.id),
        title: raw.title,
        author: raw.author_name,
        authorId: raw.author_id,
        year: raw.year,
        genre: raw.genre,
        rating: 4.8,
        available: raw.available_copies > 0,
        cover: FALLBACK_COVER,
        pages: raw.pages,
        isbn: raw.isbn,
        totalCopies: raw.total_copies,
        availableCopies: raw.available_copies,
        description: raw.description ?? 'Аннотация к данному изданию отсутствует.',
        language: 'Русский',
    };
}

function mapApiBookToDetails(raw: ApiBookRead): BookDetails {
    return {
        id: String(raw.id),
        title: raw.title,
        author: raw.author_name,
        authorId: raw.author_id,
        genre: raw.genre,
        genreText: GENRES[raw.genre] ?? raw.genre,
        year: String(raw.year),
        language: 'Русский',
        pages: String(raw.pages),
        isbn: raw.isbn,
        available: raw.available_copies > 0,
        totalCopies: raw.total_copies,
        availableCopies: raw.available_copies,
        cover: FALLBACK_COVER,
        description: raw.description ?? 'Аннотация к данному изданию отсутствует.',
    };
}

export interface SearchBooksParams {
    query?: string;
    genre?: GenreFilter;
    onlyAvailable?: boolean;
    sort?: SortOption;
    page?: number;
    limit?: number;
    signal?: AbortSignal | undefined;
}

function mapSortParam(sort: SortOption): string {
    if (sort === 'year') return '-year,title';
    if (sort === 'pages') return '-pages,title';
    if (sort === 'available_copies') return '-available_copies,title';
    return 'title';
}

export async function searchBooks(options: SearchBooksParams = {}): Promise<SearchBooksResult> {
    const {
        query = '',
        genre = '',
        onlyAvailable = false,
        sort = 'title',
        page = 1,
        limit = PAGE_LIMIT,
        signal,
    } = options;

    const data = await apiRequest<PaginatedResult<ApiBookRead>>('/api/v1/books', {
        params: {
            q: query.trim() || undefined,
            genre: genre || undefined,
            available_only: onlyAvailable ? true : undefined,
            sort: mapSortParam(sort),
            page,
            size: limit,
        },
        signal,
    });

    const totalPages = Math.max(1, Math.ceil(data.total / limit));
    return {
        books: data.items.map(mapApiBook),
        totalFound: data.total,
        page: data.page,
        totalPages,
    };
}

export async function getBookDetails(
    bookId: string,
    options: { signal?: AbortSignal | undefined } = {}
): Promise<BookDetails> {
    const data = await apiRequest<ApiBookRead>(`/api/v1/books/${encodeURIComponent(bookId)}`, {
        signal: options.signal,
    });
    return mapApiBookToDetails(data);
}

export async function getBookForEdit(
    bookId: string,
    options: { signal?: AbortSignal | undefined } = {}
): Promise<BookInput> {
    const data = await apiRequest<ApiBookRead>(`/api/v1/books/${encodeURIComponent(bookId)}`, {
        signal: options.signal,
    });
    return {
        title: data.title,
        author_id: data.author_id,
        genre: data.genre,
        year: data.year,
        pages: data.pages,
        isbn: data.isbn,
        total_copies: data.total_copies,
        available_copies: data.available_copies,
        description: data.description ?? '',
    };
}

export async function getSimilarBooks(
    book: BookDetails,
    options: { limit?: number; signal?: AbortSignal | undefined } = {}
): Promise<Book[]> {
    const res = await searchBooks({
        genre: book.genre,
        limit: (options.limit ?? 4) + 1,
        signal: options.signal,
    });
    return res.books.filter((item) => item.id !== book.id).slice(0, options.limit ?? 4);
}

export async function listAuthors(signal?: AbortSignal): Promise<Author[]> {
    const data = await apiRequest<PaginatedResult<Author>>('/api/v1/authors', {
        params: { page: 1, size: 100, sort: 'full_name' },
        signal,
    });
    return data.items;
}

export async function createBook(input: BookInput): Promise<BookDetails> {
    const data = await apiRequest<ApiBookRead>('/api/v1/books', {
        method: 'POST',
        body: {
            ...input,
            description: input.description.trim() || null,
        },
    });
    return mapApiBookToDetails(data);
}

export async function updateBook(bookId: string, input: BookInput): Promise<BookDetails> {
    const data = await apiRequest<ApiBookRead>(`/api/v1/books/${encodeURIComponent(bookId)}`, {
        method: 'PATCH',
        body: {
            ...input,
            description: input.description.trim() || null,
        },
    });
    return mapApiBookToDetails(data);
}

export function deleteBook(bookId: string): Promise<void> {
    return apiRequest<void>(`/api/v1/books/${encodeURIComponent(bookId)}`, {
        method: 'DELETE',
    });
}
