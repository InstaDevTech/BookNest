import { z } from 'zod';
import { GENRES } from '../../api/genres.js';
import type { BookInput, GenreKey } from '../../api/types.js';

const GENRE_KEYS = Object.keys(GENRES) as [GenreKey, ...GenreKey[]];
const CURRENT_YEAR = new Date().getFullYear();

const numberField = (message: string) => z.number({ error: message });

/**
 * Единственное место правил валидации формы книги (совпадает с контрактом FastAPI).
 */
export const bookSchema = z
    .object({
        title: z
            .string()
            .trim()
            .min(1, 'Укажите название книги')
            .max(200, 'Название: не более 200 символов'),
        author_id: numberField('Выберите автора из списка')
            .int('Выберите автора из списка')
            .min(1, 'Выберите автора из списка'),
        genre: z.enum(GENRE_KEYS, { error: 'Выберите жанр из списка' }),
        year: numberField('Укажите год публикации числом')
            .int('Год должен быть целым числом')
            .min(1450, 'Год публикации не может быть раньше 1450')
            .max(CURRENT_YEAR, `Год публикации не может быть позже ${CURRENT_YEAR}`),
        pages: numberField('Укажите количество страниц')
            .int('Количество страниц должно быть целым')
            .min(1, 'Минимум 1 страница')
            .max(10000, 'Не более 10 000 страниц'),
        isbn: z
            .string()
            .trim()
            .refine(
                (value) => /^(\d{9}[\dXx]|\d{13})$/.test(value.replace(/[-\s]/g, '')),
                'ISBN должен содержать 10 или 13 цифр (дефисы допустимы)'
            ),
        total_copies: numberField('Укажите общее число экземпляров')
            .int('Число экземпляров должно быть целым')
            .min(1, 'Должен быть минимум 1 экземпляр')
            .max(500, 'Не более 500 экземпляров'),
        available_copies: numberField('Укажите число доступных экземпляров')
            .int('Число экземпляров должно быть целым')
            .min(0, 'Число доступных экземпляров не может быть отрицательным'),
        description: z.string().trim().max(2000, 'Аннотация: не более 2000 символов'),
    })
    // Межполевое правило: сравнение двух значений
    .refine((values) => values.available_copies <= values.total_copies, {
        path: ['available_copies'],
        message: 'Доступных экземпляров не может быть больше, чем всего',
    });

export type BookFormValues = z.infer<typeof bookSchema>;

export const toBookInput = (values: BookFormValues): BookInput => values;

export const FORM_FIELDS = [
    'title',
    'author_id',
    'genre',
    'year',
    'pages',
    'isbn',
    'total_copies',
    'available_copies',
    'description',
] as const satisfies readonly (keyof BookFormValues)[];

export type FormFieldName = (typeof FORM_FIELDS)[number];

export function isFormField(name: string): name is FormFieldName {
    return (FORM_FIELDS as readonly string[]).includes(name);
}
