"""Repository for user-owned categories."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.category import Category
from backend.app.repositories.common import escape_like, raise_mapped_integrity_error


class CategoryRepository:
    """Data access for public.categories with explicit user_id ownership filters."""

    def list_categories(
        self,
        session: Session,
        user_id: UUID,
        *,
        kind: str | None = None,
        include_archived: bool = False,
        search: str | None = None,
    ) -> list[Category]:
        conditions = [Category.user_id == user_id]
        if not include_archived:
            conditions.append(Category.is_archived.is_(False))
        if kind in ("expense", "income"):
            conditions.append(Category.kind.in_([kind, "both"]))
        elif kind == "both":
            conditions.append(Category.kind == "both")
        if search and search.strip():
            pattern = f"%{escape_like(search.strip())}%"
            conditions.append(Category.name.ilike(pattern, escape="\\"))

        stmt = (
            select(Category)
            .where(*conditions)
            .order_by(func.lower(Category.name).asc(), Category.id.asc())
        )
        return list(session.execute(stmt).scalars().all())

    def get_by_id(
        self,
        session: Session,
        user_id: UUID,
        category_id: UUID,
        *,
        include_archived: bool = True,
    ) -> Category | None:
        conditions = [Category.id == category_id, Category.user_id == user_id]
        if not include_archived:
            conditions.append(Category.is_archived.is_(False))
        stmt = select(Category).where(*conditions)
        return session.execute(stmt).scalar_one_or_none()

    def find_active_by_name_and_kind(
        self,
        session: Session,
        user_id: UUID,
        name: str,
        target_kind: str,
    ) -> Category | None:
        normalized = name.strip().lower()
        allowed_kinds = [target_kind, "both"] if target_kind in ("expense", "income") else ["both"]
        stmt = select(Category).where(
            Category.user_id == user_id,
            Category.is_archived.is_(False),
            func.lower(func.btrim(Category.name)) == normalized,
            Category.kind.in_(allowed_kinds),
        )
        return session.execute(stmt).scalar_one_or_none()

    def find_active_any_kind_by_name(
        self,
        session: Session,
        user_id: UUID,
        name: str,
    ) -> list[Category]:
        normalized = name.strip().lower()
        stmt = select(Category).where(
            Category.user_id == user_id,
            Category.is_archived.is_(False),
            func.lower(func.btrim(Category.name)) == normalized,
        )
        return list(session.execute(stmt).scalars().all())

    def resolve_or_create_active(
        self,
        session: Session,
        user_id: UUID,
        *,
        name: str,
        target_kind: str,
    ) -> Category | None:
        """Resolve an active category for target_kind or atomically insert it."""
        clean_name = name.strip()
        existing = self.find_active_by_name_and_kind(session, user_id, clean_name, target_kind)
        if existing is not None:
            return existing

        insert_stmt = (
            pg_insert(Category)
            .values(
                user_id=user_id,
                name=clean_name,
                kind=target_kind,
                color="#64748b",
                is_archived=False,
            )
            .on_conflict_do_nothing()
        )
        session.execute(insert_stmt)
        return self.find_active_by_name_and_kind(session, user_id, clean_name, target_kind)

    def create(
        self,
        session: Session,
        user_id: UUID,
        *,
        name: str,
        kind: str,
        color: str,
    ) -> Category:
        category = Category(
            user_id=user_id,
            name=name.strip(),
            kind=kind,
            color=color,
            is_archived=False,
        )
        session.add(category)
        try:
            session.flush()
        except IntegrityError as exc:
            raise_mapped_integrity_error(
                exc,
                conflict_message="A category with this name and type already exists.",
                check_message="Invalid category name, kind, or hex color.",
            )
        session.refresh(category)
        return category

    def update(
        self,
        session: Session,
        category: Category,
        *,
        name: str,
        kind: str,
        color: str,
        is_archived: bool | None = None,
    ) -> Category:
        category.name = name.strip()
        category.kind = kind
        category.color = color
        if is_archived is not None:
            category.is_archived = is_archived
        try:
            session.flush()
        except IntegrityError as exc:
            raise_mapped_integrity_error(
                exc,
                conflict_message="A category with this name and type already exists.",
                check_message=(
                    "Cannot change category kind while linked transactions or budgets "
                    "require the existing type, or input violates constraints."
                ),
            )
        session.refresh(category)
        return category

    def archive(self, session: Session, category: Category) -> Category:
        category.is_archived = True
        session.flush()
        session.refresh(category)
        return category

    def hard_delete(self, session: Session, category: Category) -> None:
        session.delete(category)
        session.flush()
