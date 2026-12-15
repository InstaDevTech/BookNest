import { Link, Navigate, Outlet, useLocation } from 'react-router-dom';
import type { UserRole } from '../api/auth.js';
import { useAuth } from '../shared/context/AuthContext.js';
import { Spinner } from '../shared/ui/Spinner.js';

export interface RequireAuthProps {
    allowedRoles?: readonly UserRole[];
}

/** Реальная защита маршрутов по JWT и ролям (member / librarian) */
export function RequireAuth({ allowedRoles }: RequireAuthProps) {
    const { user, isAuthenticated, isReady } = useAuth();
    const location = useLocation();

    if (!isReady) {
        return <Spinner title="Проверяем авторизацию..." subtitle="" />;
    }

    if (!isAuthenticated || !user) {
        return <Navigate to="/login" replace state={{ from: location }} />;
    }

    if (allowedRoles && !allowedRoles.includes(user.role)) {
        return (
            <div className="state-box error-state" role="alert">
                <h1 className="state-title">Доступ запрещён (403)</h1>
                <p className="state-text">
                    Эта страница доступна только сотрудникам библиотеки (роль librarian).
                </p>
                <Link className="btn btn-secondary" to="/books">
                    Вернуться в каталог
                </Link>
            </div>
        );
    }

    return <Outlet />;
}
