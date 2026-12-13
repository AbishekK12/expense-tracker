"""FastAPI routes for user-owned categories."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.auth import AuthenticatedUser, get_current_user
from backend.app.database import get_db_session
from backend.app.schemas.category import (
    CategoryCreate,
    CategoryListResponse,
    CategoryResponse,
    CategoryUpdate,
)
from backend.app.services.category_service import CategoryService

router = APIRouter(prefix="/api/categories", tags=["Categories"])
_service = CategoryService()


@router.get("", response_model=CategoryListResponse)
def list_categories(
    kind: Literal["expense", "income", "both"] | None = None,
    include_archived: bool = False,
    search: str | None = Query(default=None, max_length=80),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.list_categories(
        session,
        current_user.id,
        kind=kind,
        include_archived=include_archived,
        search=search,
    )


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.create_category(session, current_user.id, payload)


@router.get("/{category_id}", response_model=CategoryResponse)
def get_category(
    category_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_category(session, current_user.id, category_id)


@router.put("/{category_id}", response_model=CategoryResponse)
def update_category(
    category_id: UUID,
    payload: CategoryUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.update_category(session, current_user.id, category_id, payload)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: UUID,
    permanent: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    _service.delete_category(
        session,
        current_user.id,
        category_id,
        permanent=permanent,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
