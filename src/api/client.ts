export const BASE_URL = 'https://openlibrary.org';

/** Базовый адрес FastAPI backend (настраивается через VITE_API_URL) */
const metaEnv = (import.meta as ImportMeta & { env?: Record<string, string | undefined> }).env;
export const BACKEND_API_URL = metaEnv?.VITE_API_URL ?? 'http://127.0.0.1:8000';

/** Базовый адрес локального stub-сервера (используется для /stub-api/books) */
export const LOCAL_API_URL = window.location.origin;

interface CacheEntry<T> {
    data: T;
    timestamp: number;
}

const responseCache = new Map<string, CacheEntry<unknown>>();
const CACHE_TTL_MS = 60 * 1000;

export interface AuthInterceptor {
    getAccessToken: () => string | null;
    refreshAccessToken: () => Promise<string | null>;
    onUnauthorized: () => void;
}

let authInterceptor: AuthInterceptor | null = null;

/** Регистрация единого перехватчика авторизации (вызывается из AuthProvider) */
export function setAuthInterceptor(interceptor: AuthInterceptor | null): void {
    authInterceptor = interceptor;
}

export class ApiError extends Error {
    public readonly status: number;
    /** Ошибки по полям формы (ответы 422 и 409), ключ - имя поля */
    public readonly fieldErrors: Readonly<Record<string, string>>;

    constructor(message: string, status = 0, fieldErrors: Record<string, string> = {}) {
        super(message);
        this.name = 'ApiError';
        this.status = status;
        this.fieldErrors = fieldErrors;
    }
}

export interface ApiRequestOptions {
    params?: Record<string, string | number | undefined>;
    signal?: AbortSignal | undefined;
    useCache?: boolean;
    retryOn5xx?: boolean;
    method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
    body?: unknown;
    formBody?: URLSearchParams;
    baseUrl?: string;
    /** Пропустить автоматическую подстановку токена и refresh при 401 (для /auth/token, /auth/refresh) */
    skipAuth?: boolean;
}

interface ErrorDetailItem {
    field?: string | null;
    message?: string;
}

interface ErrorBody {
    message?: string;
    errors?: Record<string, string>;
    field?: string;
    details?: ErrorDetailItem[];
}

async function readErrorBody(response: Response): Promise<ErrorBody | null> {
    try {
        return (await response.json()) as ErrorBody;
    } catch {
        return null;
    }
}

function extractFieldErrors(errorBody: ErrorBody | null): Record<string, string> {
    if (!errorBody) return {};
    if (errorBody.errors) return errorBody.errors;
    if (Array.isArray(errorBody.details) && errorBody.details.length > 0) {
        const mapped: Record<string, string> = {};
        for (const item of errorBody.details) {
            if (item.field && item.message) {
                mapped[item.field] = item.message;
            }
        }
        return mapped;
    }
    if (errorBody.field) {
        return { [errorBody.field]: errorBody.message ?? '' };
    }
    return {};
}

function delay(ms: number, signal?: AbortSignal): Promise<void> {
    return new Promise((resolve, reject) => {
        const timer = setTimeout(resolve, ms);
        if (signal) {
            signal.addEventListener(
                'abort',
                () => {
                    clearTimeout(timer);
                    reject(new DOMException('Aborted', 'AbortError'));
                },
                { once: true }
            );
        }
    });
}

export function buildUrl(
    endpoint: string,
    params: Record<string, string | number | undefined> = {},
    baseUrl: string = BASE_URL
): string {
    const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
    const url = new URL(`${baseUrl}${cleanEndpoint}`);
    const searchParams = new URLSearchParams();

    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== '') {
            searchParams.set(key, String(value));
        }
    });

    const queryString = searchParams.toString();
    if (queryString) {
        url.search = queryString;
    }

    return url.toString();
}

export async function apiRequest<T>(
    endpoint: string,
    options: ApiRequestOptions = {}
): Promise<T> {
    const {
        params = {},
        signal,
        method = 'GET',
        body,
        formBody,
        baseUrl,
        skipAuth = false,
        retryOn5xx = method === 'GET',
    } = options;
    const isBackendRequest = baseUrl === BACKEND_API_URL;
    const useCache = (options.useCache ?? true) && method === 'GET' && !isBackendRequest;
    const url = buildUrl(endpoint, params, baseUrl);

    if (useCache && responseCache.has(url)) {
        const cached = responseCache.get(url);
        if (cached && Date.now() - cached.timestamp < CACHE_TTL_MS) {
            return cached.data as T;
        }
        responseCache.delete(url);
    }

    let attempt = 0;
    const maxAttempts = retryOn5xx ? 2 : 1;
    let refreshedOnce = false;

    while (attempt < maxAttempts) {
        attempt += 1;

        try {
            // Единственное место, где формируются заголовки и подставляется JWT Authorization
            const headers: Record<string, string> = {
                Accept: 'application/json',
            };
            if (formBody !== undefined) {
                headers['Content-Type'] = 'application/x-www-form-urlencoded';
            } else if (body !== undefined) {
                headers['Content-Type'] = 'application/json';
            }
            if (isBackendRequest && !skipAuth && authInterceptor) {
                const token = authInterceptor.getAccessToken();
                if (token) {
                    headers.Authorization = `Bearer ${token}`;
                }
            }

            const fetchInit: RequestInit = {
                method,
                headers,
                ...(formBody !== undefined
                    ? { body: formBody.toString() }
                    : body !== undefined
                      ? { body: JSON.stringify(body) }
                      : {}),
            };
            if (signal) {
                fetchInit.signal = signal;
            }

            const response = await fetch(url, fetchInit);

            // При 401 на backend пробуем обновить токен по refresh, иначе перенаправляем на /login
            if (response.status === 401 && isBackendRequest && !skipAuth && authInterceptor) {
                if (!refreshedOnce) {
                    refreshedOnce = true;
                    const nextToken = await authInterceptor.refreshAccessToken();
                    if (nextToken) {
                        attempt -= 1;
                        continue;
                    }
                }
                authInterceptor.onUnauthorized();
            }

            if (!response.ok) {
                if (response.status >= 500 && attempt < maxAttempts) {
                    await delay(800, signal);
                    continue;
                }

                const errorBody = await readErrorBody(response);
                const fieldErrors = extractFieldErrors(errorBody);
                throw new ApiError(
                    errorBody?.message ??
                        `Ошибка HTTP ${response.status}: ${response.statusText || 'Неизвестная ошибка'}`,
                    response.status,
                    fieldErrors
                );
            }

            if (response.status === 204) {
                return undefined as T;
            }

            const data = (await response.json()) as T;

            if (useCache) {
                responseCache.set(url, {
                    data,
                    timestamp: Date.now(),
                });
            }

            return data;
        } catch (error: unknown) {
            if (error instanceof Error && error.name === 'AbortError') {
                throw error;
            }

            if (error instanceof ApiError) {
                throw error;
            }

            throw new ApiError('Отсутствует соединение с сетью или сервер недоступен', 0);
        }
    }

    throw new ApiError('Не удалось выполнить запрос к API', 0);
}
