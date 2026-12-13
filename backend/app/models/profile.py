"""ORM model for public.profiles."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CHAR, DateTime, ForeignKey, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.models.base import Base, TimestampMixin


class Profile(TimestampMixin, Base):
    """User profile 1:1 with auth.users(id) (DB FK enforced via Phase 1 migration)."""

    __tablename__ = "profiles"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str] = mapped_column(
        String(120), nullable=False, server_default=text("''")
    )
    default_currency: Mapped[str] = mapped_column(
        CHAR(3),
        ForeignKey("currencies.code"),
        nullable=False,
        server_default=text("'INR'"),
    )
    locale: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default=text("'en-IN'")
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    categories = relationship("Category", back_populates="profile", passive_deletes=True)
    transactions = relationship("Transaction", back_populates="profile", passive_deletes=True)
    budgets = relationship("Budget", back_populates="profile", passive_deletes=True)
