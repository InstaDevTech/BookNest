import type { SortOption, ThemeMode, WishlistItem } from '../../api/types.js';

const STORAGE_KEY_WISHLIST = 'booknest_wishlist_v4';
const STORAGE_KEY_THEME = 'booknest_theme_v5';

export const DEFAULT_SORT: SortOption = 'title';

export function loadFromStorage<T>(key: string, defaultValue: T): T {
    try {
        const raw = localStorage.getItem(key);
        if (raw === null) return defaultValue;
        return JSON.parse(raw) as T;
    } catch {
        return defaultValue;
    }
}

export function saveToStorage<T>(key: string, value: T): void {
    try {
        localStorage.setItem(key, JSON.stringify(value));
    } catch {
        // Игнорируем ошибку переполнения квоты localStorage
    }
}

export function loadInitialWishlist(): WishlistItem[] {
    const raw = loadFromStorage<unknown[]>(STORAGE_KEY_WISHLIST, []);
    if (!Array.isArray(raw)) return [];

    return raw
        .filter((item): item is Record<string, unknown> | string | number => item !== null && item !== undefined)
        .map((item) => {
            if (typeof item === 'object' && 'id' in item && item.id) {
                return {
                    id: String(item.id),
                    title: typeof item.title === 'string' ? item.title : 'Книга из каталога',
                    author: typeof item.author === 'string' ? item.author : 'Автор не указан',
                };
            }
            return {
                id: String(item),
                title: `Книга #${String(item)}`,
                author: 'Автор не указан',
            };
        });
}

export function saveWishlist(items: readonly WishlistItem[]): void {
    saveToStorage(STORAGE_KEY_WISHLIST, items);
}

export function loadInitialTheme(): ThemeMode {
    const saved = loadFromStorage<string>(STORAGE_KEY_THEME, '');
    if (saved === 'dark' || saved === 'light') {
        return saved;
    }
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

export function saveTheme(theme: ThemeMode): void {
    saveToStorage(STORAGE_KEY_THEME, theme);
}
