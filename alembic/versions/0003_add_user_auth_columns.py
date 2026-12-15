"""Add password_hash to users and normalize roles to member/librarian.

Revision ID: 0003_add_user_auth_columns
Revises: 0002_add_overdue_loans_view
Create Date: 2026-12-15 11:32:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_add_user_auth_columns"
down_revision: str | None = "0002_add_overdue_loans_view"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Bcrypt hash of 'BookNest123' used to backfill pre-existing seeded accounts
DEFAULT_SEED_PASSWORD_HASH = "$2b$12$rRlX7MX3dvm.A23KILygtuC./6NBsYgGmXbYbZjMBZoVRJPeQ6LSi"


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(length=255), nullable=True))
    op.execute(
        sa.text("UPDATE users SET password_hash = :pw WHERE password_hash IS NULL").bindparams(
            pw=DEFAULT_SEED_PASSWORD_HASH
        )
    )
    op.alter_column("users", "password_hash", nullable=False)

    op.drop_constraint("ck_users_role", "users", type_="check")
    op.execute("UPDATE users SET role = 'member' WHERE role = 'reader'")
    op.execute("UPDATE users SET role = 'librarian' WHERE role = 'admin'")
    op.alter_column("users", "role", server_default=sa.text("'member'"))
    op.create_check_constraint("ck_users_role", "users", "role IN ('member', 'librarian')")


def downgrade() -> None:
    op.drop_constraint("ck_users_role", "users", type_="check")
    op.execute("UPDATE users SET role = 'reader' WHERE role = 'member'")
    op.alter_column("users", "role", server_default=sa.text("'reader'"))
    op.create_check_constraint(
        "ck_users_role",
        "users",
        "role IN ('reader', 'librarian', 'admin')",
    )
    op.drop_column("users", "password_hash")
