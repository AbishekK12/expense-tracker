"""FastAPI routes for user-owned income records."""

from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.auth import AuthenticatedUser, get_current_user
from backend.app.database import get_db_session
from backend.app.schemas.income import (
    IncomeCreate,
    IncomeListResponse,
    IncomeResponse,
    IncomeUpdate,
)
from backend.app.services.income_service import IncomeService

router = APIRouter(prefix="/api/income", tags=["Income"])
_service = IncomeService()


@router.get("", response_model=IncomeListResponse)
def list_income(
    search: str | None = Query(default=None, max_length=100),
    source: str | None = Query(default=None, max_length=80),
    category_id: UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_amount: Decimal | None = Query(default=None, gt=0),
    max_amount: Decimal | None = Query(default=None, gt=0),
    currency: str | None = Query(default=None, pattern=r"^[A-Za-z]{3}$"),
    sort_by: Literal["date", "amount", "category", "description", "created_at"] = "date",
    sort_order: Literal["asc", "desc"] = "desc",
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.list_income(
        session,
        current_user.id,
        search=search,
        source=source,
        category_id=category_id,
        start_date=start_date,
        end_date=end_date,
        min_amount=min_amount,
        max_amount=max_amount,
        currency=currency,
        sort_by=sort_by,
        sort_order=sort_order,
        skip=skip,
        limit=limit,
    )


@router.post("", response_model=IncomeResponse, status_code=status.HTTP_201_CREATED)
def create_income(
    payload: IncomeCreate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.create_income(session, current_user.id, payload)


@router.get("/{income_id}", response_model=IncomeResponse)
def get_income(
    income_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.get_income(session, current_user.id, income_id)


@router.put("/{income_id}", response_model=IncomeResponse)
def update_income(
    income_id: UUID,
    payload: IncomeUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    return _service.update_income(session, current_user.id, income_id, payload)


@router.delete("/{income_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_income(
    income_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    _service.delete_income(session, current_user.id, income_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
