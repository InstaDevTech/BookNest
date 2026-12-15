import { useCallback } from 'react';
import { createBook, updateBook } from '../../api/books.js';
import type { BookDetails } from '../../api/types.js';
import { toBookInput, type BookFormValues } from './schema.js';

export type BookFormMode = 'create' | 'edit';

/** Отправка формы: создание (POST /api/v1/books) или обновление (PATCH /api/v1/books/{id}) */
export function useSaveBook(mode: BookFormMode, bookId: string | undefined) {
    return useCallback(
        (values: BookFormValues): Promise<BookDetails> => {
            const input = toBookInput(values);
            return mode === 'edit' && bookId ? updateBook(bookId, input) : createBook(input);
        },
        [mode, bookId]
    );
}
