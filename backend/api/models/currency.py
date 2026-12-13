"""ORM model for public.currencies."""

from datetime import datetime

from sqlalchemy import Boolean, CHAR, CheckConstraint, DateTime, SmallInteger, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.api.models.base import Base


class Currency(Base):
    """Supported ISO 4217 currency reference table."""

    __tablename__ = "currencies"
    __table_args__ = (
        CheckConstraint("code ~ '^[A-Z]{3}$'", name="chk_currencies_code_iso"),
        CheckConstraint("minor_unit IN (0, 2, 3)", name="chk_currencies_minor_unit"),
    )

    code: Mapped[str] = mapped_column(CHAR(3), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    symbol: Mapped[str] = mapped_column(String(8), nullable=False)
    minor_unit: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
