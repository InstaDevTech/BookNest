export type GenreKey =
    | 'programming'
    | 'architecture'
    | 'computer-science'
    | 'methodology'
    | 'fiction'
    | 'science';

export type GenreFilter = GenreKey | '';

export type SortOption = 'title' | 'year' | 'pages' | 'available_copies';

export type UiState = 'loading' | 'success' | 'empty' | 'error';

export type ThemeMode = 'light' | 'dark';

export type CatalogViewMode = 'grid' | 'table';

export type ButtonVariant = 'primary' | 'secondary' | 'outline' | 'danger' | 'wishlist';

export type BadgeVariant = 'accent' | 'success' | 'danger' | 'neutral';

export interface Author {
    id: number;
    full_name: string;
    country: string;
    birth_year: number;
    death_year: number | null;
    bio: string | null;
}

export interface Book {
    id: string;
    title: string;
    author: string;
    authorId: number;
    year: number;
    genre: GenreKey;
    rating: number;
    available: boolean;
    cover: string;
    pages: number;
    isbn: string;
    totalCopies: number;
    availableCopies: number;
    description: string;
    language: string;
}

export interface BookDetails {
    id: string;
    title: string;
    author: string;
    authorId: number;
    genre: GenreKey;
    genreText: string;
    year: string;
    language: string;
    pages: string;
    isbn: string;
    available: boolean;
    totalCopies: number;
    availableCopies: number;
    cover: string;
    description: string;
}

export interface CatalogFilters {
    query: string;
    genre: GenreFilter;
    onlyAvailable: boolean;
}

export interface WishlistItem {
    id: string;
    title: string;
    author: string;
}

export interface SearchBooksResult {
    books: Book[];
    totalFound: number;
    page: number;
    totalPages: number;
}

/** Значения формы книги, отправляемые на FastAPI backend */
export interface BookInput {
    title: string;
    author_id: number;
    genre: GenreKey;
    year: number;
    pages: number;
    isbn: string;
    total_copies: number;
    available_copies: number;
    description: string;
}

export interface LoanRecord {
    id: number;
    book_id: number;
    book_title: string;
    user_id: number;
    borrowed_at: string;
    due_date: string;
    returned_at: string | null;
    status: 'active' | 'returned' | 'overdue';
}

export interface OverdueLoanRecord {
    loan_id: number;
    book_id: number;
    book_title: string;
    book_isbn: string;
    user_id: number;
    reader_name: string;
    reader_email: string;
    student_card_no: string | null;
    borrowed_at: string;
    due_date: string;
    days_overdue: number;
}

export interface PaginatedResult<T> {
    items: T[];
    total: number;
    page: number;
    size: number;
}
