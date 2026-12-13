"""Synthetic in-memory repository harness mirroring Phase 1 PostgreSQL constraints & RLS."""

from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

from backend.app.config import AuthSettings
from backend.app.database import get_db_session
from backend.app.auth import get_auth_settings_dep
from backend.app.exceptions import ConflictError, ValidationDomainError
from backend.app.models import Budget, Category, Currency, Profile, Transaction
from backend.app.routes import budgets as budget_routes
from backend.app.routes import categories as category_routes
from backend.app.routes import expenses as expense_routes
from backend.app.routes import income as income_routes
from backend.app.routes import insights as insights_routes
from backend.app.services.budget_service import BudgetService
from backend.app.services.category_service import CategoryService
from backend.app.services.expense_service import ExpenseService
from backend.app.services.income_service import IncomeService
from backend.app.services.insights_service import InsightsService
from tests.conftest import SYNTHETIC_HS256_SECRET, SYNTHETIC_ISSUER


def _default_currencies() -> dict[str, Currency]:
    now = datetime.now(timezone.utc)
    return {
        "INR": Currency(code="INR", name="Indian Rupee", symbol="₹", minor_unit=2, is_active=True, created_at=now),
        "USD": Currency(code="USD", name="US Dollar", symbol="$", minor_unit=2, is_active=True, created_at=now),
        "EUR": Currency(code="EUR", name="Euro", symbol="€", minor_unit=2, is_active=True, created_at=now),
        "JPY": Currency(code="JPY", name="Japanese Yen", symbol="¥", minor_unit=0, is_active=True, created_at=now),
        "KWD": Currency(code="KWD", name="Kuwaiti Dinar", symbol="KD", minor_unit=3, is_active=True, created_at=now),
    }


class InMemoryDatabase:
    """In-memory store enforcing user_id isolation, disjoint slots, and soft deletes."""

    def __init__(self) -> None:
        self.currencies: dict[str, Currency] = _default_currencies()
        self.profiles: dict[UUID, Profile] = {}
        self.categories: list[Category] = []
        self.transactions: list[Transaction] = []
        self.budgets: list[Budget] = []

    def ensure_profile(self, user_id: UUID, email: str = "", default_currency: str = "INR") -> Profile:
        if user_id not in self.profiles:
            now = datetime.now(timezone.utc)
            self.profiles[user_id] = Profile(
                id=user_id,
                email=email,
                full_name="Synthetic User",
                default_currency=default_currency,
                locale="en-IN",
                created_at=now,
                updated_at=now,
            )
        return self.profiles[user_id]


class InMemoryCurrencyRepo:
    def __init__(self, db: InMemoryDatabase) -> None:
        self.db = db

    def get_active(self, _session, code: str) -> Currency | None:
        curr = self.db.currencies.get(code.strip().upper())
        return curr if curr and curr.is_active else None

    def list_active(self, _session) -> list[Currency]:
        return [c for _, c in sorted(self.db.currencies.items()) if c.is_active]


class InMemoryProfileRepo:
    def __init__(self, db: InMemoryDatabase) -> None:
        self.db = db

    def get_by_id(self, _session, user_id: UUID) -> Profile | None:
        p = self.db.profiles.get(user_id)
        return p if p and p.deleted_at is None else None

    def get_default_currency(self, session, user_id: UUID) -> str:
        p = self.get_by_id(session, user_id)
        return p.default_currency if p else "INR"


class InMemoryCategoryRepo:
    def __init__(self, db: InMemoryDatabase) -> None:
        self.db = db

    def _slots(self, kind: str) -> set[str]:
        return {"expense", "income"} if kind == "both" else {kind}

    def _check_unique_active_slots(
        self, user_id: UUID, name: str, kind: str, *, exclude_id: UUID | None = None
    ) -> None:
        norm = name.strip().lower()
        needed = self._slots(kind)
        for cat in self.db.categories:
            if cat.user_id == user_id and not cat.is_archived and cat.id != exclude_id:
                if cat.name.strip().lower() == norm and (self._slots(cat.kind) & needed):
                    raise ConflictError("A category with this name and type already exists.")

    def list_categories(
        self, _session, user_id: UUID, *, kind=None, include_archived=False, search=None
    ) -> list[Category]:
        rows = [c for c in self.db.categories if c.user_id == user_id]
        if not include_archived:
            rows = [c for c in rows if not c.is_archived]
        if kind in ("expense", "income"):
            rows = [c for c in rows if c.kind in (kind, "both")]
        elif kind == "both":
            rows = [c for c in rows if c.kind == "both"]
        if search and search.strip():
            term = search.strip().lower()
            rows = [c for c in rows if term in c.name.lower()]
        return sorted(rows, key=lambda c: (c.name.lower(), str(c.id)))

    def get_by_id(
        self, _session, user_id: UUID, category_id: UUID, *, include_archived=True
    ) -> Category | None:
        for c in self.db.categories:
            if c.id == category_id and c.user_id == user_id:
                if include_archived or not c.is_archived:
                    return c
        return None

    def find_active_by_name_and_kind(
        self, _session, user_id: UUID, name: str, target_kind: str
    ) -> Category | None:
        norm = name.strip().lower()
        allowed = (target_kind, "both") if target_kind in ("expense", "income") else ("both",)
        for c in self.db.categories:
            if (
                c.user_id == user_id
                and not c.is_archived
                and c.name.strip().lower() == norm
                and c.kind in allowed
            ):
                return c
        return None

    def resolve_or_create_active(
        self, session, user_id: UUID, *, name: str, target_kind: str
    ) -> Category | None:
        existing = self.find_active_by_name_and_kind(session, user_id, name, target_kind)
        if existing is not None:
            return existing
        return self.create(session, user_id, name=name, kind=target_kind, color="#64748b")

    def create(self, _session, user_id: UUID, *, name: str, kind: str, color: str) -> Category:
        self._check_unique_active_slots(user_id, name, kind)
        now = datetime.now(timezone.utc)
        cat = Category(
            id=uuid4(),
            user_id=user_id,
            name=name.strip(),
            kind=kind,
            color=color,
            is_archived=False,
            created_at=now,
            updated_at=now,
        )
        self.db.categories.append(cat)
        return cat

    def update(
        self, _session, category: Category, *, name: str, kind: str, color: str, is_archived=None
    ) -> Category:
        target_archived = category.is_archived if is_archived is None else is_archived
        if not target_archived:
            self._check_unique_active_slots(category.user_id, name, kind, exclude_id=category.id)
        if kind != category.kind and kind != "both":
            for tx in self.db.transactions:
                if tx.category_id == category.id and tx.user_id == category.user_id and tx.transaction_type != kind:
                    raise ValidationDomainError(
                        "Cannot change category kind while linked transactions require the existing type."
                    )
            if kind != "expense":
                for b in self.db.budgets:
                    if b.category_id == category.id and b.user_id == category.user_id:
                        raise ValidationDomainError(
                            "Cannot change category kind while linked budgets require expense or both."
                        )
        category.name = name.strip()
        category.kind = kind
        category.color = color
        category.is_archived = target_archived
        category.updated_at = datetime.now(timezone.utc)
        return category

    def archive(self, _session, category: Category) -> Category:
        category.is_archived = True
        category.updated_at = datetime.now(timezone.utc)
        return category

    def hard_delete(self, _session, category: Category) -> None:
        for tx in self.db.transactions:
            if tx.category_id == category.id and tx.user_id == category.user_id:
                tx.category_id = None
        for b in self.db.budgets:
            if b.category_id == category.id and b.user_id == category.user_id:
                b.category_id = None
        self.db.categories = [c for c in self.db.categories if c.id != category.id]


class InMemoryTransactionRepo:
    def __init__(self, db: InMemoryDatabase) -> None:
        self.db = db

    def _filter(
        self,
        user_id: UUID,
        *,
        transaction_type=None,
        search=None,
        category=None,
        category_id=None,
        start_date=None,
        end_date=None,
        min_amount=None,
        max_amount=None,
        currency=None,
    ) -> list[Transaction]:
        rows = [
            t
            for t in self.db.transactions
            if t.user_id == user_id and t.deleted_at is None
        ]
        if transaction_type is not None:
            rows = [t for t in rows if t.transaction_type == transaction_type]
        if search and search.strip():
            term = search.strip().lower()
            rows = [
                t
                for t in rows
                if term in t.description.lower() or term in t.category_name.lower()
            ]
        if category and category.strip():
            cat_norm = category.strip().lower()
            rows = [t for t in rows if t.category_name.strip().lower() == cat_norm]
        if category_id is not None:
            rows = [t for t in rows if t.category_id == category_id]
        if start_date is not None:
            rows = [t for t in rows if t.transaction_date >= start_date]
        if end_date is not None:
            rows = [t for t in rows if t.transaction_date <= end_date]
        if min_amount is not None:
            rows = [t for t in rows if t.amount >= min_amount]
        if max_amount is not None:
            rows = [t for t in rows if t.amount <= max_amount]
        if currency and currency.strip():
            code = currency.strip().upper()
            rows = [t for t in rows if t.currency.strip().upper() == code]
        return rows

    def list_transactions(
        self,
        _session,
        user_id: UUID,
        *,
        transaction_type: str,
        search=None,
        category=None,
        category_id=None,
        start_date=None,
        end_date=None,
        min_amount=None,
        max_amount=None,
        currency=None,
        sort_by="date",
        sort_order="desc",
        skip=0,
        limit=50,
    ) -> tuple[list[Transaction], int]:
        rows = self._filter(
            user_id,
            transaction_type=transaction_type,
            search=search,
            category=category,
            category_id=category_id,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
            currency=currency,
        )
        key_fns = {
            "date": lambda t: (t.transaction_date, str(t.id)),
            "amount": lambda t: (t.amount, str(t.id)),
            "category": lambda t: (t.category_name.lower(), str(t.id)),
            "description": lambda t: (t.description.lower(), str(t.id)),
            "created_at": lambda t: (t.created_at, str(t.id)),
        }
        rows.sort(key=key_fns.get(sort_by, key_fns["date"]), reverse=(sort_order != "asc"))
        return rows[skip : skip + limit], len(rows)

    def get_by_id(
        self, _session, user_id: UUID, transaction_id: UUID, *, transaction_type=None
    ) -> Transaction | None:
        for t in self.db.transactions:
            if t.id == transaction_id and t.user_id == user_id and t.deleted_at is None:
                if transaction_type is None or t.transaction_type == transaction_type:
                    return t
        return None

    def create(
        self,
        _session,
        user_id: UUID,
        *,
        transaction_type: str,
        description: str,
        category_name: str,
        category_id: UUID | None,
        amount: Decimal,
        currency: str,
        transaction_date: date,
    ) -> Transaction:
        now = datetime.now(timezone.utc)
        tx = Transaction(
            id=uuid4(),
            user_id=user_id,
            category_id=category_id,
            transaction_type=transaction_type,
            description=description.strip(),
            category_name=category_name.strip(),
            amount=amount,
            currency=currency.upper(),
            transaction_date=transaction_date,
            created_at=now,
            updated_at=now,
            deleted_at=None,
        )
        self.db.transactions.append(tx)
        return tx

    def update(
        self,
        _session,
        tx: Transaction,
        *,
        description: str,
        category_name: str,
        category_id: UUID | None,
        amount: Decimal,
        currency: str,
        transaction_date: date,
    ) -> Transaction:
        tx.description = description.strip()
        tx.category_name = category_name.strip()
        tx.category_id = category_id
        tx.amount = amount
        tx.currency = currency.upper()
        tx.transaction_date = transaction_date
        tx.updated_at = datetime.now(timezone.utc)
        return tx

    def soft_delete(self, _session, tx: Transaction) -> None:
        tx.deleted_at = datetime.now(timezone.utc)

    def sum_totals_by_type(
        self, _session, user_id: UUID, *, currency: str, start_date=None, end_date=None
    ) -> tuple[Decimal, Decimal, int, int]:
        rows = self._filter(user_id, currency=currency, start_date=start_date, end_date=end_date)
        inc = sum((t.amount for t in rows if t.transaction_type == "income"), Decimal("0"))
        exp = sum((t.amount for t in rows if t.transaction_type == "expense"), Decimal("0"))
        inc_cnt = sum(1 for t in rows if t.transaction_type == "income")
        exp_cnt = sum(1 for t in rows if t.transaction_type == "expense")
        return inc, exp, inc_cnt, exp_cnt

    def list_recent(self, _session, user_id: UUID, *, currency: str, limit=8) -> list[Transaction]:
        rows = self._filter(user_id, currency=currency)
        rows.sort(key=lambda t: (t.transaction_date, t.created_at, str(t.id)), reverse=True)
        return rows[:limit]

    def aggregate_monthly(
        self, _session, user_id: UUID, *, currency: str, start_date: date, end_date: date
    ) -> list[tuple[int, int, str, Decimal]]:
        rows = self._filter(user_id, currency=currency, start_date=start_date, end_date=end_date)
        totals: dict[tuple[int, int, str], Decimal] = defaultdict(lambda: Decimal("0"))
        for t in rows:
            totals[(t.transaction_date.year, t.transaction_date.month, t.transaction_type)] += t.amount
        return [(yr, mo, tt, val) for (yr, mo, tt), val in totals.items()]

    def aggregate_by_category(
        self, _session, user_id: UUID, *, currency: str, transaction_type="expense", start_date=None, end_date=None
    ) -> list[tuple[str, Decimal, int]]:
        rows = self._filter(
            user_id,
            transaction_type=transaction_type,
            currency=currency,
            start_date=start_date,
            end_date=end_date,
        )
        grouped: dict[str, tuple[str, Decimal, int]] = {}
        for t in rows:
            norm = t.category_name.strip().lower()
            label, amt, cnt = grouped.get(norm, (t.category_name, Decimal("0"), 0))
            grouped[norm] = (min(label, t.category_name), amt + t.amount, cnt + 1)
        return sorted(grouped.values(), key=lambda x: (-x[1], x[0]))

    def list_for_report(
        self, _session, user_id: UUID, *, currency: str, start_date=None, end_date=None, category=None, transaction_type=None
    ) -> list[Transaction]:
        rows = self._filter(
            user_id,
            transaction_type=transaction_type,
            category=category,
            currency=currency,
            start_date=start_date,
            end_date=end_date,
        )
        rows.sort(key=lambda t: (t.transaction_date, str(t.id)), reverse=True)
        return rows

    def list_currency_summaries(
        self, _session, user_id: UUID, *, start_date=None, end_date=None
    ) -> list[tuple[str, str, Decimal, int]]:
        rows = self._filter(user_id, start_date=start_date, end_date=end_date)
        grouped: dict[tuple[str, str], tuple[Decimal, int]] = {}
        for t in rows:
            key = (t.currency.strip().upper(), t.transaction_type)
            amt, cnt = grouped.get(key, (Decimal("0"), 0))
            grouped[key] = (amt + t.amount, cnt + 1)
        return [(c, tt, amt, cnt) for (c, tt), (amt, cnt) in sorted(grouped.items())]


class InMemoryBudgetRepo:
    def __init__(self, db: InMemoryDatabase) -> None:
        self.db = db

    def _check_unique(
        self, user_id: UUID, category_name: str, budget_month: date, currency: str, *, exclude_id: UUID | None = None
    ) -> None:
        norm = category_name.strip().lower()
        curr = currency.upper()
        for b in self.db.budgets:
            if (
                b.user_id == user_id
                and b.deleted_at is None
                and b.id != exclude_id
                and b.category_name.strip().lower() == norm
                and b.budget_month == budget_month
                and b.currency.upper() == curr
            ):
                raise ConflictError("A budget already exists for this category and month.")

    def list_budgets(self, _session, user_id: UUID, *, budget_month=None, category=None, currency=None) -> list[Budget]:
        rows = [b for b in self.db.budgets if b.user_id == user_id and b.deleted_at is None]
        if budget_month is not None:
            rows = [b for b in rows if b.budget_month == budget_month]
        if category and category.strip():
            norm = category.strip().lower()
            rows = [b for b in rows if b.category_name.strip().lower() == norm]
        if currency and currency.strip():
            code = currency.strip().upper()
            rows = [b for b in rows if b.currency.strip().upper() == code]
        rows.sort(key=lambda b: (-b.budget_month.toordinal(), b.category_name.lower(), str(b.id)))
        return rows

    def get_by_id(self, _session, user_id: UUID, budget_id: UUID) -> Budget | None:
        for b in self.db.budgets:
            if b.id == budget_id and b.user_id == user_id and b.deleted_at is None:
                return b
        return None

    def create(
        self, _session, user_id: UUID, *, category_id, category_name, budget_month, amount, currency
    ) -> Budget:
        self._check_unique(user_id, category_name, budget_month, currency)
        now = datetime.now(timezone.utc)
        budget = Budget(
            id=uuid4(),
            user_id=user_id,
            category_id=category_id,
            category_name=category_name.strip(),
            budget_month=budget_month,
            amount=amount,
            currency=currency.upper(),
            created_at=now,
            updated_at=now,
            deleted_at=None,
        )
        self.db.budgets.append(budget)
        return budget

    def update(
        self, _session, budget: Budget, *, category_id, category_name, budget_month, amount, currency
    ) -> Budget:
        self._check_unique(budget.user_id, category_name, budget_month, currency, exclude_id=budget.id)
        budget.category_id = category_id
        budget.category_name = category_name.strip()
        budget.budget_month = budget_month
        budget.amount = amount
        budget.currency = currency.upper()
        budget.updated_at = datetime.now(timezone.utc)
        return budget

    def soft_delete(self, _session, budget: Budget) -> None:
        budget.deleted_at = datetime.now(timezone.utc)

    def compute_spent_for_budgets(self, _session, user_id: UUID, budgets: list[Budget]) -> dict[UUID, Decimal]:
        result: dict[UUID, Decimal] = {}
        for b in budgets:
            total = Decimal("0")
            for t in self.db.transactions:
                if (
                    t.user_id == user_id
                    and t.transaction_type == "expense"
                    and t.deleted_at is None
                    and t.currency.upper() == b.currency.upper()
                    and t.transaction_date.year == b.budget_month.year
                    and t.transaction_date.month == b.budget_month.month
                ):
                    if b.category_id is not None and t.category_id == b.category_id:
                        total += t.amount
                    elif (
                        b.category_id is None
                        and t.category_id is None
                        and t.category_name.strip().lower() == b.category_name.strip().lower()
                    ):
                        total += t.amount
            result[b.id] = total
        return result


def mount_in_memory_backend(monkeypatch, app) -> InMemoryDatabase:
    """Wire synthetic in-memory repositories and synthetic HS256 auth onto FastAPI app."""
    db = InMemoryDatabase()
    currency_repo = InMemoryCurrencyRepo(db)
    profile_repo = InMemoryProfileRepo(db)
    category_repo = InMemoryCategoryRepo(db)
    transaction_repo = InMemoryTransactionRepo(db)
    budget_repo = InMemoryBudgetRepo(db)

    monkeypatch.setattr(
        expense_routes,
        "_service",
        ExpenseService(transaction_repo, category_repo, currency_repo, profile_repo),
    )
    monkeypatch.setattr(
        income_routes,
        "_service",
        IncomeService(transaction_repo, category_repo, currency_repo, profile_repo),
    )
    monkeypatch.setattr(
        category_routes,
        "_service",
        CategoryService(category_repo),
    )
    monkeypatch.setattr(
        budget_routes,
        "_service",
        BudgetService(budget_repo, category_repo, currency_repo, profile_repo),
    )
    insights_svc = InsightsService(transaction_repo, budget_repo, currency_repo, profile_repo)
    insights_svc.budget_service = BudgetService(budget_repo, category_repo, currency_repo, profile_repo)
    monkeypatch.setattr(insights_routes, "_service", insights_svc)

    dummy_session = SimpleNamespace(
        execute=lambda *_args, **_kwargs: SimpleNamespace(scalar_one_or_none=lambda: None),
        get=lambda *_args, **_kwargs: None,
    )
    app.dependency_overrides[get_db_session] = lambda: dummy_session
    app.dependency_overrides[get_auth_settings_dep] = lambda: AuthSettings(
        jwks_url=None,
        jwt_issuer=SYNTHETIC_ISSUER,
        jwt_audience="authenticated",
        jwt_secret=SYNTHETIC_HS256_SECRET,
    )
    return db
