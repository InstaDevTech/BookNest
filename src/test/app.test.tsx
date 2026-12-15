import { render, screen, waitFor } from '@testing-library/react';
import { userEvent } from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LoginPage } from '../pages/LoginPage.js';
import { RegisterPage } from '../pages/RegisterPage.js';
import { AuthProvider } from '../shared/context/AuthContext.js';
import { ErrorBoundary } from '../shared/ui/ErrorBoundary.js';

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
    return new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json', ...headers },
    });
}

describe('BookNest React Client Behavior', () => {
    afterEach(() => {
        vi.restoreAllMocks();
    });

    it('LoginPage displays unified server error on 401 and redirects on success', async () => {
        const user = userEvent.setup();
        const fetchMock = vi
            .spyOn(globalThis, 'fetch')
            .mockResolvedValueOnce(
                jsonResponse(
                    {
                        code: 'UNAUTHORIZED',
                        message: 'Неверный e-mail или пароль',
                        details: [],
                        request_id: 'req-login-401',
                    },
                    401,
                    { 'X-Request-ID': 'req-login-401' }
                )
            )
            .mockResolvedValueOnce(
                jsonResponse({
                    access_token: 'access.jwt.token',
                    refresh_token: 'refresh.jwt.token',
                    token_type: 'bearer',
                })
            )
            .mockResolvedValueOnce(
                jsonResponse({
                    id: 1,
                    email: 'ivan.petrov@edu.ektu.kz',
                    full_name: 'Иван Петров',
                    role: 'member',
                    is_active: true,
                    created_at: '2026-12-15T00:00:00Z',
                })
            );

        render(
            <AuthProvider>
                <MemoryRouter initialEntries={['/login?next=/loans']}>
                    <Routes>
                        <Route path="/login" element={<LoginPage />} />
                        <Route path="/loans" element={<h1>Мои выдачи</h1>} />
                    </Routes>
                </MemoryRouter>
            </AuthProvider>
        );

        await user.type(screen.getByLabelText('E-mail'), 'ivan.petrov@edu.ektu.kz');
        await user.type(screen.getByLabelText('Пароль'), 'WrongPass1');
        await user.click(screen.getByRole('button', { name: 'Войти' }));

        expect(await screen.findByRole('alert')).toHaveTextContent('Неверный e-mail или пароль');

        await user.clear(screen.getByLabelText('Пароль'));
        await user.type(screen.getByLabelText('Пароль'), 'BookNest123');
        await user.click(screen.getByRole('button', { name: 'Войти' }));

        await waitFor(() => {
            expect(screen.getByRole('heading', { name: 'Мои выдачи' })).toBeInTheDocument();
        });
        expect(fetchMock).toHaveBeenCalledTimes(3);
    });

    it('RegisterPage blocks weak password client-side via accessible error alert', async () => {
        const user = userEvent.setup();
        const fetchMock = vi.spyOn(globalThis, 'fetch');

        render(
            <AuthProvider>
                <MemoryRouter initialEntries={['/register']}>
                    <Routes>
                        <Route path="/register" element={<RegisterPage />} />
                    </Routes>
                </MemoryRouter>
            </AuthProvider>
        );

        await user.type(screen.getByLabelText('Полное имя'), 'Тестовый Читатель');
        await user.type(screen.getByLabelText('E-mail'), 'reader@edu.ektu.kz');
        await user.type(screen.getByLabelText('Пароль'), 'onlyletters');
        await user.click(screen.getByRole('button', { name: 'Зарегистрироваться' }));

        expect(await screen.findByRole('alert')).toHaveTextContent(
            'Пароль должен содержать буквы и цифры'
        );
        expect(fetchMock).not.toHaveBeenCalled();
    });

    it('ErrorBoundary catches render crash and shows recovery UI', () => {
        vi.spyOn(console, 'error').mockImplementation(() => {});
        function BrokenComponent(): never {
            throw new Error('Тестовый сбой компонента');
        }

        render(
            <ErrorBoundary>
                <BrokenComponent />
            </ErrorBoundary>
        );

        expect(screen.getByRole('alert')).toHaveTextContent('Что-то пошло не так');
        expect(screen.getByRole('alert')).toHaveTextContent('Тестовый сбой компонента');
        expect(screen.getByRole('button', { name: 'Попробовать снова' })).toBeInTheDocument();
        expect(screen.getByRole('button', { name: 'Вернуться в каталог' })).toBeInTheDocument();
    });
});
