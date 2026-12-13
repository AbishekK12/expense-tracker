"""ORM model for public.budgets."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    String,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin


class Budget(TimestampMixin, Base):
    """Monthly category spending cap with NUMERIC(18, 4) precision."""

    __tablename__ = "budgets"
    __table_args__ = (
        CheckConstraint(
            "char_length(btrim(category_name)) > 0",
            name="chk_budgets_category_name_non_empty",
        ),
        CheckConstraint(
            "EXTRACT(DAY FROM budget_month) = 1",
            name="chk_budgets_month_first_day",
        ),
        CheckConstraint("amount > 0", name="chk_budgets_amount_positive"),
        ForeignKeyConstraint(
            ["category_id", "user_id"],
            ["categories.id", "categories.user_id"],
            name="fk_budgets_category_owner",
            ondelete="SET NULL",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    category_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    category_name: Mapped[str] = mapped_column(String(80), nullable=False)
    budget_month: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True), nullable=False
    )
    currency: Mapped[str] = mapped_column(
        CHAR(3),
        ForeignKey("currencies.code"),
        nullable=False,
        server_default=text("'INR'"),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    profile = relationship("Profile", back_populates="budgets")
