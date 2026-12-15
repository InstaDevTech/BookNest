/** Относительный базовый URL клиента (в разработке запросы /api/* идут через Vite dev-proxy) */
const metaEnv = (import.meta as ImportMeta & { env?: Record<string, string | undefined> }).env;
export const API_BASE_URL = metaEnv?.VITE_API_BASE_URL ?? '';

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
    public readonly code: string;
    public readonly requestId: string | null;
    /** Ошибки по полям формы (ответы 422 и 409), ключ - имя поля */
    public readonly fieldErrors: Readonly<Record<string, string>>;

    constructor(
        message: string,
        status = 0,
        fieldErrors: Record<string, string> = {},
        code = 'UNKNOWN_ERROR',
        requestId: string | null = null
    ) {
        super(message);
        this.name = 'ApiError';
        this.status = status;
        this.code = code;
        this.fieldErrors = fieldErrors;
        this.requestId = requestId;
    }
}

export interface ApiRequestOptions {
    params?: Record<string, string | number | boolean | undefined>;
    signal?: AbortSignal | undefined;
    method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
    body?: unknown;
    formBody?: URLSearchParams;
    /** Пропустить подстановку токена и refresh при 401 (для /auth/token, /auth/refresh) */
    skipAuth?: boolean;
}

interface ErrorDetailItem {
    field?: string | null;
    message?: string;
}

interface UnifiedErrorBody {
    code?: string;
    message?: string;
    details?: ErrorDetailItem[];
    request_id?: string;
}

async function readErrorBody(response: Response): Promise<UnifiedErrorBody | null> {
    try {
        return (await response.json()) as UnifiedErrorBody;
    } catch {
        return null;
    }
}

function extractFieldErrors(errorBody: UnifiedErrorBody | null): Record<string, string> {
    if (!errorBody || !Array.isArray(errorBody.details)) return {};
    const mapped: Record<string, string> = {};
    for (const item of errorBody.details) {
        if (item.field && item.message) {
            mapped[item.field] = item.message;
        }
    }
    return mapped;
}

export function buildUrl(
    endpoint: string,
    params: Record<string, string | number | boolean | undefined> = {}
): string {
    const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
    const searchParams = new URLSearchParams();

    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== '') {
            searchParams.set(key, String(value));
        }
    });

    const queryString = searchParams.toString();
    const base = API_BASE_URL.replace(/\/$/, '');
    return `${base}${cleanEndpoint}${queryString ? `?${queryString}` : ''}`;
}

export async function apiRequest<T>(
    endpoint: string,
    options: ApiRequestOptions = {}
): Promise<T> {
    const { params = {}, signal, method = 'GET', body, formBody, skipAuth = false } = options;
    const url = buildUrl(endpoint, params);

    let refreshedOnce = false;

    while (true) {
        try {
            // Единственное место формирования заголовков и подстановки JWT Bearer токена
            const headers: Record<string, string> = {
                Accept: 'application/json',
            };
            if (formBody !== undefined) {
                headers['Content-Type'] = 'application/x-www-form-urlencoded';
            } else if (body !== undefined) {
                headers['Content-Type'] = 'application/json';
            }
            if (!skipAuth && authInterceptor) {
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

            // 401 -> однократная попытка обновить access-токен; при неудаче переход на /login
            if (response.status === 401 && !skipAuth && authInterceptor) {
                if (!refreshedOnce) {
                    refreshedOnce = true;
                    const nextToken = await authInterceptor.refreshAccessToken();
                    if (nextToken) {
                        continue;
                    }
                }
                authInterceptor.onUnauthorized();
            }

            if (!response.ok) {
                const errorBody = await readErrorBody(response);
                const fieldErrors = extractFieldErrors(errorBody);
                const requestId =
                    errorBody?.request_id ?? response.headers.get('X-Request-ID') ?? null;
                throw new ApiError(
                    errorBody?.message ??
                        `Сервер вернул ошибку ${response.status} (${response.statusText || 'Неизвестная ошибка'})`,
                    response.status,
                    fieldErrors,
                    errorBody?.code ?? `HTTP_${response.status}`,
                    requestId
                );
            }

            if (response.status === 204) {
                return undefined as T;
            }

            return (await response.json()) as T;
        } catch (error: unknown) {
            if (error instanceof Error && error.name === 'AbortError') {
                throw error;
            }
            if (error instanceof ApiError) {
                throw error;
            }
            throw new ApiError(
                'Не удалось связаться с сервером BookNest. Проверьте, запущен ли backend.',
                0,
                {},
                'NETWORK_ERROR',
                null
            );
        }
    }
}
