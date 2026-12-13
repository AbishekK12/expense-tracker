"""Repository for user profile preferences."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import CURRENCY_CODE
from backend.app.models.profile import Profile


class ProfileRepository:
    """Data access for public.profiles scoped to authenticated user_id."""

    def get_by_id(self, session: Session, user_id: UUID) -> Profile | None:
        stmt = select(Profile).where(
            Profile.id == user_id,
            Profile.deleted_at.is_(None),
        )
        return session.execute(stmt).scalar_one_or_none()

    def get_default_currency(self, session: Session, user_id: UUID) -> str:
        stmt = select(Profile.default_currency).where(
            Profile.id == user_id,
            Profile.deleted_at.is_(None),
        )
        code = session.execute(stmt).scalar_one_or_none()
        return str(code).strip().upper() if code else CURRENCY_CODE
