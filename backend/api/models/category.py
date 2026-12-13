"""ORM model for public.categories."""

from uuid import UUID

from sqlalchemy import (
    Boolean,
    CHAR,
    CheckConstraint,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.api.models.base import Base, TimestampMixin


class Category(TimestampMixin, Base):
    """User-owned expense/income classification category."""

    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint("char_length(btrim(name)) > 0", name="chk_categories_name_non_empty"),
        CheckConstraint("kind IN ('expense', 'income', 'both')", name="chk_categories_kind"),
        CheckConstraint("color ~ '^#[0-9A-Fa-f]{6}$'", name="chk_categories_color_hex"),
        UniqueConstraint("id", "user_id", name="uq_categories_id_user"),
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
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    kind: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default=text("'expense'")
    )
    color: Mapped[str] = mapped_column(
        CHAR(7), nullable=False, server_default=text("'#64748b'")
    )
    is_archived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    profile = relationship("Profile", back_populates="categories")
