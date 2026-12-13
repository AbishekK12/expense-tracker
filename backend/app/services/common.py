"""Shared domain helpers for Decimal monetary precision, currency, dates, and CSV safety."""

import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import re
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.exceptions import BadRequestError, ValidationDomainError
from backend.app.models.currency import Currency
from backend.app.repositories.category_repo import CategoryRepository
from backend.app.repositories.currency_repo import CurrencyRepository
from backend.app.repositories.profile_repo import ProfileRepository

_MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_MAX_NUMERIC_18_4 = Decimal("100000000000000")
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def quantize_money(amount: Decimal, minor_unit: int) -> Decimal:
    """Quantize a Decimal monetary value to the currency's ISO 4217 minor unit."""
    quantum = Decimal("1") if minor_unit == 0 else Decimal(10) ** -minor_unit
    return amount.quantize(quantum, rounding=ROUND_HALF_UP)


def validate_and_quantize_amount(
    amount: Decimal,
    minor_unit: int,
    currency_code: str,
) -> Decimal:
    """Validate finite positive amount precision against currency minor_unit and NUMERIC(18, 4)."""
    if not amount.is_finite() or amount <= 0:
        raise ValidationDomainError("Amount must be a positive finite decimal.")
    if amount >= _MAX_NUMERIC_18_4:
        raise ValidationDomainError("Amount exceeds maximum supported precision.")

    normalized = amount.normalize()
    exponent = normalized.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -minor_unit:
        raise ValidationDomainError(
            f"Amount for {currency_code} cannot exceed {minor_unit} decimal place(s)."
        )
    return quantize_money(amount, minor_unit)


def compute_percentage(part: Decimal, whole: Decimal) -> Decimal:
    """Compute a percentage rounded to 2 decimal places using Decimal."""
    if whole <= 0:
        return Decimal("0.00")
    return ((part / whole) * Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def resolve_currency(
    session: Session,
    currency_repo: CurrencyRepository,
    profile_repo: ProfileRepository,
    user_id: UUID,
    requested_currency: str | None = None,
) -> Currency:
    """Resolve and validate an active ISO 4217 currency from request or user profile."""
    code = (
        requested_currency.strip().upper()
        if requested_currency
        else profile_repo.get_default_currency(session, user_id)
    )
    currency = currency_repo.get_active(session, code)
    if currency is None:
        raise ValidationDomainError(f"Unsupported or inactive currency '{code}'.")
    return currency


def parse_month(month_str: str | None) -> date:
    """Parse YYYY-MM (or default to current month) into first-of-month date."""
    if month_str is None:
        today = date.today()
        return date(today.year, today.month, 1)
    cleaned = month_str.strip()
    if not _MONTH_PATTERN.match(cleaned):
        raise BadRequestError("month must use YYYY-MM format.")
    year, month = int(cleaned[:4]), int(cleaned[5:7])
    return date(year, month, 1)


def month_bounds(month_start: date) -> tuple[date, date]:
    """Return inclusive (first_day, last_day) bounds for a month_start date."""
    last_day = calendar.monthrange(month_start.year, month_start.month)[1]
    return month_start, date(month_start.year, month_start.month, last_day)


def validate_date_range(start_date: date | None, end_date: date | None) -> None:
    """Reject inverted date ranges."""
    if start_date is not None and end_date is not None and start_date > end_date:
        raise BadRequestError("start_date cannot be after end_date.")


def validate_amount_range(min_amount: Decimal | None, max_amount: Decimal | None) -> None:
    """Reject inverted amount ranges."""
    if min_amount is not None and max_amount is not None and min_amount > max_amount:
        raise BadRequestError("min_amount cannot be greater than max_amount.")


def resolve_transaction_category(
    session: Session,
    category_repo: CategoryRepository,
    user_id: UUID,
    *,
    target_kind: str,
    category_name: str | None,
    category_id: UUID | None,
    existing_category_id: UUID | None = None,
) -> tuple[UUID | None, str]:
    """Resolve category ownership/kind/archival rules and return (category_id, label)."""
    if category_id is not None:
        cat = category_repo.get_by_id(
            session, user_id, category_id, include_archived=True
        )
        if cat is None:
            raise ValidationDomainError("Referenced category does not exist.")
        if cat.kind not in (target_kind, "both"):
            raise ValidationDomainError(
                f"Category '{cat.name}' (kind='{cat.kind}') is incompatible with {target_kind}."
            )
        if cat.is_archived and category_id != existing_category_id:
            raise ValidationDomainError(
                f"Archived category '{cat.name}' cannot be assigned to new or reassigned records."
            )
        label = category_name.strip() if category_name and category_name.strip() else cat.name
        return cat.id, label

    if not category_name or not category_name.strip():
        raise ValidationDomainError("Category name cannot be empty.")

    clean_name = category_name.strip()
    resolved = category_repo.resolve_or_create_active(
        session,
        user_id,
        name=clean_name,
        target_kind=target_kind,
    )
    if resolved is None:
        raise ValidationDomainError("Unable to resolve category.")
    return resolved.id, clean_name


def sanitize_csv_cell(value: object) -> str:
    """Format a value safely for CSV export, neutralizing spreadsheet formula injection."""
    if value is None:
        return ""
    if isinstance(value, Decimal):
        text_val = format(value, "f")
    else:
        text_val = str(value)
    if text_val.startswith(_CSV_FORMULA_PREFIXES):
        return f"'{text_val}"
    return text_val
