"""FastAPI routes for monthly category budgets."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.auth import AuthenticatedUser, get_current_user
from backend.app.database import get_db_session
from backend.app.schemas.budget import (
    BudgetCreate,
    BudgetListResponse,
    BudgetResponse,
    BudgetUpdate,
)
from backend.app.services.budget_service import BudgetService

router = APIRouter(prefix="/api/budgets", tags=["Budgets"])
_service = BudgetService()


@router.get("", response_model=BudgetListResponse)
def list_budgets(
    month: str | None = None,
    category: str | None = Query(default=None, max_length=80),
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    over_budget: bool | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.list_budgets(
        session,
        current_user.id,
        month=month,
        category=category,
        currency=currency,
        over_budget=over_budget,
        skip=skip,
        limit=limit,
    )


@router.post("", response_model=BudgetResponse, status_code=status.HTTP_201_CREATED)
def create_budget(
    payload: BudgetCreate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.create_budget(session, current_user.id, payload)


@router.get("/{budget_id}", response_model=BudgetResponse)
def get_budget(
    budget_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_budget(session, current_user.id, budget_id)


@router.put("/{budget_id}", response_model=BudgetResponse)
def update_budget(
    budget_id: UUID,
    payload: BudgetUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.update_budget(session, current_user.id, budget_id, payload)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(
    budget_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    _service.delete_budget(session, current_user.id, budget_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
