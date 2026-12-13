"""Business logic for user-owned categories."""

from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.exceptions import NotFoundError
from backend.app.models.category import Category
from backend.app.repositories.category_repo import CategoryRepository
from backend.app.schemas.category import (
    CategoryCreate,
    CategoryListResponse,
    CategoryResponse,
    CategoryUpdate,
)


def _to_category_response(category: Category) -> CategoryResponse:
    return CategoryResponse(
        id=str(category.id),
        name=category.name,
        kind=category.kind,  # type: ignore[arg-type]
        color=category.color,
        is_archived=category.is_archived,
        created_at=category.created_at,
        updated_at=category.updated_at,
    )


class CategoryService:
    """Service layer for category creation, listing, updates, and archival."""

    def __init__(self, category_repo: CategoryRepository | None = None) -> None:
        self.category_repo = category_repo or CategoryRepository()

    def list_categories(
        self,
        session: Session,
        user_id: UUID,
        *,
        kind: str | None = None,
        include_archived: bool = False,
        search: str | None = None,
    ) -> CategoryListResponse:
        rows = self.category_repo.list_categories(
            session,
            user_id,
            kind=kind,
            include_archived=include_archived,
            search=search,
        )
        items = [_to_category_response(row) for row in rows]
        return CategoryListResponse(items=items, total=len(items))

    def get_category(
        self,
        session: Session,
        user_id: UUID,
        category_id: UUID,
    ) -> CategoryResponse:
        category = self.category_repo.get_by_id(session, user_id, category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        return _to_category_response(category)

    def create_category(
        self,
        session: Session,
        user_id: UUID,
        payload: CategoryCreate,
    ) -> CategoryResponse:
        category = self.category_repo.create(
            session,
            user_id,
            name=payload.name,
            kind=payload.kind,
            color=payload.color,
        )
        return _to_category_response(category)

    def update_category(
        self,
        session: Session,
        user_id: UUID,
        category_id: UUID,
        payload: CategoryUpdate,
    ) -> CategoryResponse:
        category = self.category_repo.get_by_id(session, user_id, category_id)
        if category is None:
            raise NotFoundError("Category not found.")
        updated = self.category_repo.update(
            session,
            category,
            name=payload.name,
            kind=payload.kind,
            color=payload.color,
            is_archived=payload.is_archived,
        )
        return _to_category_response(updated)

    def delete_category(
        self,
        session: Session,
        user_id: UUID,
        category_id: UUID,
        *,
        permanent: bool = False,
    ) -> None:
        if permanent:
            category = self.category_repo.get_by_id(
                session, user_id, category_id, include_archived=True
            )
            if category is None:
                raise NotFoundError("Category not found.")
            self.category_repo.hard_delete(session, category)
            return

        category = self.category_repo.get_by_id(
            session, user_id, category_id, include_archived=False
        )
        if category is None:
            raise NotFoundError("Category not found.")
        self.category_repo.archive(session, category)
