"""Pydantic v2 request and response schemas for monthly budgets."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.schemas.common import (
    CurrencyCode,
    MoneyAmount,
    MoneyFloat,
    strip_required_text,
)


class BudgetCreate(BaseModel):
    category: str | None = Field(default=None, min_length=1, max_length=80)
    category_id: UUID | None = None
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    amount: MoneyAmount
    currency: CurrencyCode | None = None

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


class BudgetUpdate(BudgetCreate):
    pass


class BudgetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    category: str
    category_id: str | None = None
    month: str
    amount: MoneyFloat
    spent: MoneyFloat
    remaining: MoneyFloat
    overspent: MoneyFloat
    utilization_percent: MoneyFloat
    over_budget: bool
    currency: str = "INR"
    created_at: datetime | None = None
    updated_at: datetime | None = None


class BudgetListResponse(BaseModel):
    items: list[BudgetResponse]
    total: int
    skip: int = 0
    limit: int = 50
    has_more: bool = False
