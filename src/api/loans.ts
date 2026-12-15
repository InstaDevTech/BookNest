import { apiRequest } from './client.js';
import type { LoanRecord, OverdueLoanRecord, PaginatedResult } from './types.js';

export function listLoans(
    page = 1,
    size = 20,
    signal?: AbortSignal
): Promise<PaginatedResult<LoanRecord>> {
    return apiRequest<PaginatedResult<LoanRecord>>('/api/v1/loans', {
        params: { page, size },
        signal,
    });
}

export function listOverdueLoans(
    page = 1,
    size = 20,
    signal?: AbortSignal
): Promise<PaginatedResult<OverdueLoanRecord>> {
    return apiRequest<PaginatedResult<OverdueLoanRecord>>('/api/v1/loans/overdue', {
        params: { page, size },
        signal,
    });
}

export function issueLoan(bookId: number): Promise<LoanRecord> {
    return apiRequest<LoanRecord>('/api/v1/loans', {
        method: 'POST',
        body: { book_id: bookId },
    });
}

export function returnLoan(loanId: number): Promise<LoanRecord> {
    return apiRequest<LoanRecord>(`/api/v1/loans/${loanId}`, {
        method: 'PATCH',
    });
}
