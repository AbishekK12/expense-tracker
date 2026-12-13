"""Pydantic v2 request and response schemas for categories."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.schemas.common import strip_required_text


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    kind: Literal["expense", "income", "both"] = "expense"
    color: str = Field(default="#64748b", pattern=r"^#[0-9A-Fa-f]{6}$")

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return strip_required_text(value, "Category name")


class CategoryUpdate(CategoryCreate):
    is_archived: bool | None = None


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    kind: Literal["expense", "income", "both"]
    color: str
    is_archived: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CategoryListResponse(BaseModel):
    items: list[CategoryResponse]
    total: int
