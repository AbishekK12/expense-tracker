"""Shared Pydantic v2 types and validators for PaisaFlow API schemas."""

from decimal import Decimal, InvalidOperation
import math
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, Field, PlainSerializer


def parse_decimal_amount(value: Any) -> Decimal:
    """Convert numeric input to a finite Decimal without binary float drift."""
    if isinstance(value, bool):
        raise ValueError("Amount must be a valid number, not a boolean.")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Amount must be a finite number.")
        dec = Decimal(str(value))
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Amount cannot be empty.")
        try:
            dec = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValueError("Amount must be a valid decimal number.") from exc
    else:
        raise ValueError("Amount must be a valid number.")

    if not dec.is_finite():
        raise ValueError("Amount must be a finite number.")
    return dec


def normalize_currency_code(value: Any) -> Any:
    """Normalize ISO 4217 currency code strings to uppercase."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Currency code must be a 3-letter string.")
    return value.strip().upper()


def strip_required_text(value: str, field_name: str = "This field") -> str:
    """Trim whitespace and reject blank strings."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty.")
    return cleaned


MoneyAmount = Annotated[
    Decimal,
    BeforeValidator(parse_decimal_amount),
    Field(gt=Decimal("0")),
]

MoneyFloat = Annotated[
    Decimal,
    PlainSerializer(lambda v: float(v), return_type=float, when_used="json"),
]

CurrencyCode = Annotated[
    str,
    BeforeValidator(normalize_currency_code),
    Field(pattern=r"^[A-Z]{3}$"),
]


class ErrorResponse(BaseModel):
    """Standard error payload returned on 4xx/5xx responses."""

    detail: str
