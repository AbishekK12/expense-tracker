from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.auth import AuthenticatedUser, get_current_user
from backend.app.config import (
    CURRENCY_CODE,
    CURRENCY_SYMBOL,
    get_cors_origins,
    get_database_settings,
)
from backend.app.database import (
    create_runtime_db_engine,
    create_session_factory,
    get_db_session,
)
from backend.app.exceptions import DomainError
from backend.app.models import Profile
from backend.app.repositories import CurrencyRepository
from backend.app.routes.budgets import router as budgets_router
from backend.app.routes.categories import router as categories_router
from backend.app.routes.expenses import router as expenses_router
from backend.app.routes.income import router as income_router
from backend.app.routes.insights import router as insights_router


@asynccontextmanager
async def lifespan(fastapi_app: FastAPI):
    """Initialize and cleanly dispose the SQLAlchemy runtime engine across app lifespan."""
    fastapi_app.state.db_engine = None
    fastapi_app.state.session_factory = None
    settings = get_database_settings()
    if settings.database_url:
        engine = create_runtime_db_engine(settings)
        fastapi_app.state.db_engine = engine
        fastapi_app.state.session_factory = create_session_factory(engine)
    try:
        yield
    finally:
        if fastapi_app.state.db_engine is not None:
            fastapi_app.state.db_engine.dispose()
            fastapi_app.state.db_engine = None
            fastapi_app.state.session_factory = None


app = FastAPI(
    title="PaisaFlow Expense Tracker API",
    version="1.0.0",
    description="Personal finance API for expenses, income, budgets, categories and reports. Default currency: INR.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
def domain_exception_handler(_request: Request, exc: DomainError) -> JSONResponse:
    """Return domain validation, conflict, or not-found errors cleanly."""
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(SQLAlchemyError)
def sqlalchemy_exception_handler(_request: Request, _exc: SQLAlchemyError) -> JSONResponse:
    """Return a sanitized error response without leaking SQL details or credentials."""
    return JSONResponse(status_code=500, content={"detail": "A database error occurred."})


app.include_router(expenses_router)
app.include_router(income_router)
app.include_router(categories_router)
app.include_router(budgets_router)
app.include_router(insights_router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "currency": CURRENCY_CODE, "currency_symbol": CURRENCY_SYMBOL}


@app.get("/api/config", tags=["Configuration"])
def app_config():
    return {"currency": CURRENCY_CODE, "currency_symbol": CURRENCY_SYMBOL}


@app.get("/api/auth/me", tags=["Authentication"])
def current_user_context(
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    """Verify JWT authentication, restricted DB role, and transaction-local auth.uid()."""
    db_uid = session.execute(text("SELECT auth.uid()")).scalar_one_or_none()
    profile = session.get(Profile, current_user.id)
    return {
        "user_id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
        "db_auth_uid": str(db_uid) if db_uid is not None else None,
        "profile_exists": profile is not None,
    }


@app.get("/api/currencies", tags=["Configuration"])
def list_currencies(
    _current_user: AuthenticatedUser = Depends(get_current_user),
    session: Session = Depends(get_db_session),
):
    """Return active ISO 4217 currencies from PostgreSQL."""
    currencies = CurrencyRepository().list_active(session)
    return {
        "items": [
            {
                "code": c.code.strip().upper(),
                "name": c.name,
                "symbol": c.symbol,
                "minor_unit": c.minor_unit,
            }
            for c in currencies
        ],
        "total": len(currencies),
    }
