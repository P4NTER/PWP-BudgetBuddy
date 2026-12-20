from calendar import monthrange
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.config import BUDGET_WARNING_THRESHOLD
from app.models import Budget, Transaction
from app.schemas import BudgetAlert, BudgetResponse, BudgetStatus, BudgetUpsert
from app.services.category_service import get_user_category


def to_money(value: Decimal | int | float | None) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def month_date_range(month: int, year: int) -> tuple[date, date]:
    last_day = monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def _budget_status(usage_percent: float) -> BudgetStatus:
    if usage_percent >= 100:
        return "exceeded"
    if usage_percent >= BUDGET_WARNING_THRESHOLD * 100:
        return "warning"
    return "ok"


def _calculate_spent(
    db: Session,
    user_id: int,
    month: int,
    year: int,
    category_id: int | None,
) -> Decimal:
    start_date, end_date = month_date_range(month, year)
    query = select(func.sum(Transaction.amount)).where(
        Transaction.user_id == user_id,
        Transaction.type == "expense",
        Transaction.transaction_date.between(start_date, end_date),
    )
    if category_id is not None:
        query = query.where(Transaction.category_id == category_id)
    return to_money(db.scalar(query))


def _to_budget_response(
    db: Session,
    budget: Budget,
    category_name: str | None = None,
) -> BudgetResponse:
    limit_amount = to_money(budget.limit_amount)
    spent_amount = _calculate_spent(
        db,
        budget.user_id,
        budget.month,
        budget.year,
        budget.category_id,
    )
    usage_percent = round(float(spent_amount / limit_amount * 100), 2)
    resolved_name = (
        category_name
        if category_name is not None
        else (budget.category.name if budget.category else None)
    )
    return BudgetResponse(
        id=budget.id,
        category_id=budget.category_id,
        category_name=resolved_name,
        month=budget.month,
        year=budget.year,
        limit_amount=limit_amount,
        spent_amount=spent_amount,
        remaining_amount=limit_amount - spent_amount,
        usage_percent=usage_percent,
        status=_budget_status(usage_percent),
    )


def list_budgets(
    db: Session,
    user_id: int,
    month: int | None,
    year: int | None,
) -> list[BudgetResponse]:
    today = date.today()
    target_month = month or today.month
    target_year = year or today.year
    query = (
        select(Budget)
        .options(joinedload(Budget.category))
        .where(
            Budget.user_id == user_id,
            Budget.month == target_month,
            Budget.year == target_year,
        )
        .order_by(Budget.category_id.is_not(None), Budget.category_id)
    )
    return [_to_budget_response(db, budget) for budget in db.scalars(query)]


def upsert_budget(db: Session, user_id: int, payload: BudgetUpsert) -> BudgetResponse:
    category_name = None
    if payload.category_id is not None:
        category = get_user_category(db, user_id, payload.category_id)
        if category.type != "expense":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Limit można ustawić wyłącznie dla kategorii wydatków.",
            )
        category_name = category.name

    category_filter = (
        Budget.category_id.is_(None)
        if payload.category_id is None
        else Budget.category_id == payload.category_id
    )
    budget = db.scalar(
        select(Budget).where(
            Budget.user_id == user_id,
            Budget.month == payload.month,
            Budget.year == payload.year,
            category_filter,
        )
    )
    if budget is None:
        budget = Budget(
            user_id=user_id,
            category_id=payload.category_id,
            month=payload.month,
            year=payload.year,
            limit_amount=payload.limit_amount,
        )
        db.add(budget)
    else:
        budget.limit_amount = payload.limit_amount

    db.commit()
    db.refresh(budget)
    return _to_budget_response(db, budget, category_name=category_name)


def check_budget_alerts(
    db: Session,
    user_id: int,
    category_id: int,
    transaction_date: date,
) -> list[BudgetAlert]:
    budgets = db.scalars(
        select(Budget)
        .options(joinedload(Budget.category))
        .where(
            Budget.user_id == user_id,
            Budget.month == transaction_date.month,
            Budget.year == transaction_date.year,
            or_(Budget.category_id.is_(None), Budget.category_id == category_id),
        )
        .order_by(Budget.category_id.is_not(None))
    )

    alerts: list[BudgetAlert] = []
    for budget in budgets:
        state = _to_budget_response(db, budget)
        if state.status == "ok":
            continue

        is_general = budget.category_id is None
        label = "Budżet ogólny" if is_general else f"Budżet kategorii {state.category_name}"
        action = "został przekroczony" if state.status == "exceeded" else "zbliża się do limitu"

        alerts.append(
            BudgetAlert(
                scope="general" if is_general else "category",
                category_id=state.category_id,
                category_name=state.category_name,
                month=state.month,
                year=state.year,
                limit_amount=state.limit_amount,
                spent_amount=state.spent_amount,
                usage_percent=state.usage_percent,
                status=state.status,
                message=f"{label} {action} ({state.usage_percent}%).",
            )
        )
    return alerts