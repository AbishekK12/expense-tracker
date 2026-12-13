"""Shared SQLAlchemy DeclarativeBase and column mixins for PaisaFlow."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, MetaData, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base ORM class scoped to the PostgreSQL `public` schema."""

    metadata = MetaData(schema="public")


class TimestampMixin:
    """Standard UTC creation and update timestamps managed by PostgreSQL."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


def uuid_pk_column() -> Mapped[UUID]:
    """Return a standard PostgreSQL UUID primary key column."""
    return mapped_column(Uuid(as_uuid=True), primary_key=True)
