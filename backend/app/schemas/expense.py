"""Pydantic v2 request and response schemas for expenses."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.schemas.common import (
    CurrencyCode,
    MoneyAmount,
    MoneyFloat,
    strip_required_text,
)


class ExpenseCreate(BaseModel):
    description: str = Field(min_length=1, max_length=200)
    amount: MoneyAmount
    category: str | None = Field(default=None, min_length=1, max_length=80)
    category_id: UUID | None = None
    currency: CurrencyCode | None = None
    expense_date: date

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        return strip_required_text(value, "Description")

    @field_validator("category")
    @classmethod
    def clean_category(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return strip_required_text(value, "Category")

    @model_validator(mode="after")
    def ensure_category_present(self):
        if self.category is None and self.category_id is None:
            raise ValueError("Either 'category' or 'category_id' must be provided.")
        return self


class ExpenseUpdate(ExpenseCreate):
    pass


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    description: str
    amount: MoneyFloat
    category: str
    category_id: str | None = None
    currency: str = "INR"
    expense_date: date
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ExpenseListResponse(BaseModel):
    items: list[ExpenseResponse]
    total: int
    currency: str
    skip: int = 0
    limit: int = 50
    has_more: bool = False
