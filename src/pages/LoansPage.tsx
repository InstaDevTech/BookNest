import { useCallback, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ApiError } from '../api/client.js';
import { listLoans, listOverdueLoans, returnLoan } from '../api/loans.js';
import { useAuth } from '../shared/context/AuthContext.js';
import { useFetch } from '../shared/hooks/useFetch.js';
import { Badge } from '../shared/ui/Badge.js';
import { Button } from '../shared/ui/Button.js';
import { EmptyState } from '../shared/ui/EmptyState.js';
import { ErrorBox } from '../shared/ui/ErrorBox.js';
import { Spinner } from '../shared/ui/Spinner.js';

export function LoansPage() {
    const navigate = useNavigate();
    const { isLibrarian } = useAuth();
    const [returningId, setReturningId] = useState<number | null>(null);
    const [actionError, setActionError] = useState<string | null>(null);

    const loansFetcher = useCallback((signal: AbortSignal) => listLoans(1, 50, signal), []);
    const loansQuery = useFetch(loansFetcher);

    const overdueFetcher = useCallback(
        (signal: AbortSignal) =>
            isLibrarian
                ? listOverdueLoans(1, 50, signal)
                : Promise.resolve({ items: [], total: 0, page: 1, size: 50 }),
        [isLibrarian]
    );
    const overdueQuery = useFetch(overdueFetcher);

    const handleReturn = async (loanId: number) => {
        setActionError(null);
        setReturningId(loanId);
        try {
            await returnLoan(loanId);
            loansQuery.reload();
            if (isLibrarian) overdueQuery.reload();
        } catch (err: unknown) {
            setActionError(err instanceof ApiError ? err.message : 'Не удалось вернуть книгу.');
        } finally {
            setReturningId(null);
        }
    };

    const loans = loansQuery.data?.items ?? [];
    const overdue = overdueQuery.data?.items ?? [];

    return (
        <>
            <h1>{isLibrarian ? 'Все выдачи библиотеки' : 'Мои выдачи'}</h1>

            {actionError && (
                <div className="form-error" role="alert">
                    {actionError}
                </div>
            )}

            {loansQuery.status === 'loading' && <Spinner title="Загружаем список выдач..." />}
            {loansQuery.status === 'error' && (
                <ErrorBox error={loansQuery.error} onRetry={loansQuery.reload} />
            )}
            {loansQuery.status === 'success' && loans.length === 0 && (
                <EmptyState
                    title="У вас пока нет выданных книг"
                    description="Откройте любую доступную книгу в каталоге и нажмите «Взять книгу»."
                    actionLabel="Перейти в каталог"
                    onAction={() => navigate('/books')}
                />
            )}

            {loansQuery.status === 'success' && loans.length > 0 && (
                <ul className="wishlist-list">
                    {loans.map((loan) => (
                        <li key={loan.id} className="wishlist-item">
                            <div>
                                <Link
                                    to={`/books/${loan.book_id}`}
                                    className="wishlist-item-title"
                                >
                                    #{loan.id} · {loan.book_title}
                                </Link>
                                <p className="form-hint">
                                    Вернуть до: {loan.due_date}{' '}
                                    <Badge
                                        variant={
                                            loan.status === 'returned'
                                                ? 'neutral'
                                                : loan.status === 'overdue'
                                                  ? 'danger'
                                                  : 'success'
                                        }
                                    >
                                        {loan.status === 'returned'
                                            ? 'Возвращена'
                                            : loan.status === 'overdue'
                                              ? 'Просрочена'
                                              : 'Активна'}
                                    </Badge>
                                </p>
                            </div>

                            {loan.status !== 'returned' && (
                                <Button
                                    variant="primary"
                                    size="sm"
                                    disabled={returningId === loan.id}
                                    onClick={() => void handleReturn(loan.id)}
                                >
                                    {returningId === loan.id ? 'Возвращаем...' : 'Вернуть книгу'}
                                </Button>
                            )}
                        </li>
                    ))}
                </ul>
            )}

            {isLibrarian && overdueQuery.status === 'success' && overdue.length > 0 && (
                <section className="content-card">
                    <h2>Просроченные выдачи (VIEW v_overdue_loans)</h2>
                    <ul className="wishlist-list">
                        {overdue.map((row) => (
                            <li key={row.loan_id} className="wishlist-item">
                                <span>
                                    <strong>{row.book_title}</strong> — {row.reader_name} (
                                    {row.reader_email}) · просрочка {row.days_overdue} дн.
                                </span>
                                <Badge variant="danger">до {row.due_date}</Badge>
                            </li>
                        ))}
                    </ul>
                </section>
            )}
        </>
    );
}
