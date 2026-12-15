import { apiRequest, BACKEND_API_URL } from './client.js';

export type UserRole = 'member' | 'librarian';

export interface AuthUser {
    id: number;
    email: string;
    full_name: string;
    role: UserRole;
    is_active: boolean;
    created_at: string;
}

export interface TokenPair {
    access_token: string;
    refresh_token: string;
    token_type: 'bearer';
}

export interface RegisterPayload {
    email: string;
    full_name: string;
    password: string;
}

export function registerUser(payload: RegisterPayload): Promise<AuthUser> {
    return apiRequest<AuthUser>('/api/v1/auth/register', {
        method: 'POST',
        body: payload,
        baseUrl: BACKEND_API_URL,
        skipAuth: true,
    });
}

export function loginWithPassword(email: string, password: string): Promise<TokenPair> {
    const form = new URLSearchParams();
    form.set('username', email);
    form.set('password', password);
    return apiRequest<TokenPair>('/api/v1/auth/token', {
        method: 'POST',
        formBody: form,
        baseUrl: BACKEND_API_URL,
        skipAuth: true,
    });
}

export function refreshAuthTokens(refreshToken: string): Promise<TokenPair> {
    return apiRequest<TokenPair>('/api/v1/auth/refresh', {
        method: 'POST',
        body: { refresh_token: refreshToken },
        baseUrl: BACKEND_API_URL,
        skipAuth: true,
    });
}

export function fetchCurrentUser(signal?: AbortSignal): Promise<AuthUser> {
    return apiRequest<AuthUser>('/api/v1/auth/me', {
        method: 'GET',
        baseUrl: BACKEND_API_URL,
        useCache: false,
        signal,
    });
}
