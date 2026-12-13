"""Repository for ISO 4217 currency reference records."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.currency import Currency


class CurrencyRepository:
    """Read-only queries for public.currencies."""

    def get_active(self, session: Session, code: str) -> Currency | None:
        normalized = code.strip().upper()
        stmt = select(Currency).where(
            Currency.code == normalized,
            Currency.is_active.is_(True),
        )
        return session.execute(stmt).scalar_one_or_none()

    def list_active(self, session: Session) -> list[Currency]:
        stmt = (
            select(Currency)
            .where(Currency.is_active.is_(True))
            .order_by(Currency.code.asc())
        )
        return list(session.execute(stmt).scalars().all())
