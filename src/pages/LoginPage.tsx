import { useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { ApiError } from '../api/client.js';
import { useAuth } from '../shared/context/AuthContext.js';
import { Button } from '../shared/ui/Button.js';
import { FormField } from '../shared/ui/FormField.js';

interface LocationState {
    from?: { pathname: string; search: string };
}

export function LoginPage() {
    const { isAuthenticated, login } = useAuth();
    const navigate = useNavigate();
    const location = useLocation();
    const [searchParams] = useSearchParams();

    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState<string | null>(null);
    const [isSubmitting, setIsSubmitting] = useState(false);

    const from = (location.state as LocationState | null)?.from;
    const nextParam = searchParams.get('next');
    const safeNext = nextParam && nextParam.startsWith('/') && !nextParam.startsWith('//') ? nextParam : null;
    const target = from ? `${from.pathname}${from.search}` : (safeNext ?? '/books');

    if (isAuthenticated) {
        return <Navigate to={target} replace />;
    }

    const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
        event.preventDefault();
        setError(null);
        setIsSubmitting(true);
        try {
            await login(email.trim(), password);
            navigate(target, { replace: true });
        } catch (err: unknown) {
            if (err instanceof ApiError) {
                setError(err.message);
            } else {
                setError('Не удалось выполнить вход. Попробуйте ещё раз.');
            }
        } finally {
            setIsSubmitting(false);
        }
    };

    return (
        <>
            <h1>Вход в BookNest</h1>
            <form
                noValidate
                className="book-form content-card"
                aria-busy={isSubmitting}
                onSubmit={(event) => void handleSubmit(event)}
            >
                {error && (
                    <div className="form-error" role="alert">
                        {error}
                    </div>
                )}

                <FormField id="login-email" label="E-mail">
                    {(control) => (
                        <input
                            type="email"
                            autoComplete="username"
                            className="form-control"
                            value={email}
                            placeholder="ivan.petrov@edu.ektu.kz"
                            onChange={(event) => setEmail(event.target.value)}
                            {...control}
                        />
                    )}
                </FormField>

                <FormField id="login-password" label="Пароль">
                    {(control) => (
                        <input
                            type="password"
                            autoComplete="current-password"
                            className="form-control"
                            value={password}
                            onChange={(event) => setPassword(event.target.value)}
                            {...control}
                        />
                    )}
                </FormField>

                <div className="book-details-actions">
                    <Button type="submit" variant="primary" disabled={isSubmitting}>
                        {isSubmitting ? 'Входим...' : 'Войти'}
                    </Button>
                    <Link className="btn btn-secondary" to="/register">
                        Регистрация
                    </Link>
                </div>
            </form>
        </>
    );
}
