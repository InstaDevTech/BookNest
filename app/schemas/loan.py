"""Pydantic schemas for book loans and the v_overdue_loans SQL VIEW report."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

LoanStatus = Literal["active", "returned", "overdue"]


class LoanCreate(BaseModel):
    """Request schema for issuing a book loan via POST /api/v1/loans."""

    book_id: int = Field(..., ge=1, description="Идентификатор выдаваемой книги", examples=[1])
    user_id: int | None = Field(
        default=None,
        ge=1,
        description="Идентификатор читателя (для member подставляется автоматически)",
        examples=[9],
    )
    due_date: date | None = Field(
        default=None,
        description="Плановая дата возврата (по умолчанию +14 дней от сегодня)",
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator("due_date")
    @classmethod
    def check_due_date_not_in_past(cls, value: date | None) -> date | None:
        """Ensure requested due_date is not earlier than today."""
        if value is not None and value < date.today():
            raise ValueError("Дата возврата (due_date) не может быть в прошлом")
        return value


class LoanRead(BaseModel):
    """Public representation of a loan record."""

    id: int = Field(..., ge=1, description="Идентификатор выдачи")
    book_id: int = Field(..., ge=1, description="Идентификатор книги")
    book_title: str = Field(..., description="Название выданной книги")
    user_id: int = Field(..., ge=1, description="Идентификатор читателя")
    borrowed_at: datetime = Field(..., description="Дата и время выдачи (UTC)")
    due_date: date = Field(..., description="Плановая дата возврата")
    returned_at: datetime | None = Field(default=None, description="Фактическая дата возврата")
    status: LoanStatus = Field(..., description="Статус выдачи")

    model_config = ConfigDict(from_attributes=True)


class OverdueLoanRead(BaseModel):
    """Report row returned from the PostgreSQL v_overdue_loans VIEW."""

    loan_id: int = Field(..., ge=1)
    book_id: int = Field(..., ge=1)
    book_title: str
    book_isbn: str
    user_id: int = Field(..., ge=1)
    reader_name: str
    reader_email: str
    student_card_no: str | None = None
    borrowed_at: datetime
    due_date: date
    days_overdue: int = Field(..., ge=1)

    model_config = ConfigDict(from_attributes=True)
