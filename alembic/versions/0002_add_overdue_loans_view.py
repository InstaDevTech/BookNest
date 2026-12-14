"""Add v_overdue_loans SQL VIEW for overdue loan reporting.

Revision ID: 0002_add_overdue_loans_view
Revises: 0001_initial_schema
Create Date: 2026-12-14 08:36:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_add_overdue_loans_view"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE VIEW v_overdue_loans AS
        SELECT
            l.id AS loan_id,
            l.book_id,
            b.title AS book_title,
            b.isbn AS book_isbn,
            l.user_id,
            u.full_name AS reader_name,
            u.email AS reader_email,
            p.student_card_no,
            l.borrowed_at,
            l.due_date,
            (CURRENT_DATE - l.due_date) AS days_overdue
        FROM loans l
        JOIN books b ON b.id = l.book_id
        JOIN users u ON u.id = l.user_id
        LEFT JOIN profiles p ON p.user_id = u.id
        WHERE l.returned_at IS NULL
          AND l.due_date < CURRENT_DATE
        ORDER BY days_overdue DESC, l.id ASC;
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS v_overdue_loans;")
