"""Shared SQLAlchemy repository helpers and SQLSTATE error mapping."""

from typing import NoReturn

from sqlalchemy.exc import IntegrityError

from backend.app.exceptions import ConflictError, ValidationDomainError


def escape_like(value: str) -> str:
    """Escape SQL LIKE/ILIKE wildcard characters (%, _, \\)."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def extract_sqlstate(exc: IntegrityError) -> str | None:
    """Safely extract PostgreSQL 5-character SQLSTATE from a SQLAlchemy IntegrityError."""
    orig = getattr(exc, "orig", None)
    if orig is None:
        return None
    sqlstate = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    return str(sqlstate) if sqlstate else None


def raise_mapped_integrity_error(
    exc: IntegrityError,
    *,
    conflict_message: str = "A conflicting record already exists.",
    fk_message: str = "Referenced record does not exist or is not accessible.",
    check_message: str = "Input violates database validation constraints.",
) -> NoReturn:
    """Translate PostgreSQL IntegrityError SQLSTATEs into clean domain exceptions."""
    sqlstate = extract_sqlstate(exc)
    if sqlstate == "23505":
        raise ConflictError(conflict_message) from None
    if sqlstate == "23503":
        raise ValidationDomainError(fk_message) from None
    if sqlstate == "23514":
        raise ValidationDomainError(check_message) from None
    raise exc
