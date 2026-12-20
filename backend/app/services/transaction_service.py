from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Category, Transaction
from app.schemas import (
    CategorySummaryItem,
    SummaryResponse,
    TransactionCreate,
    TransactionCreateResponse,
    TransactionResponse,
    TransactionType,
    TransactionUpdate,
)
from app.services.budget_service import (
    check_budget_alerts,
    month_date_range,
    to_money,
)
from app.services.category_service import get_user_category


def _to_transaction_response(
    transaction: Transaction,
    category_name: str | None = None,
) -> TransactionResponse:
    resolved_name = (
        category_name
        if category_name is not None
        else (transaction.category.name if transaction.category else None)
    )
    return TransactionResponse(
        id=transaction.id,
        user_id=transaction.user_id,
        category_id=transaction.category_id,
        category_name=resolved_name,
        amount=transaction.amount,
        type=transaction.type,
        description=transaction.description,
        transaction_date=transaction.transaction_date,
        created_at=transaction.created_at,
    )


def _get_user_transaction(
    db: Session,
    user_id: int,
    transaction_id: int,
) -> Transaction:
    transaction = db.scalar(
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.id == transaction_id, Transaction.user_id == user_id)
    )
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nie znaleziono transakcji.",
        )
    return transaction


def _validate_category_match(
    db: Session,
    user_id: int,
    category_id: int,
    transaction_type: TransactionType,
) -> Category:
    category = get_user_category(db, user_id, category_id)
    if category.type != transaction_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Typ transakcji musi być zgodny z typem kategorii.",
        )
    return category


def list_transactions(
    db: Session,
    user_id: int,
    date_from: date | None,
    date_to: date | None,
    category_id: int | None,
    transaction_type: TransactionType | None,
    search: str | None,
) -> list[TransactionResponse]:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Data początkowa nie może być późniejsza niż data końcowa.",
        )

    query = (
        select(Transaction)
        .options(joinedload(Transaction.category))
        .where(Transaction.user_id == user_id)
    )
    if date_from:
        query = query.where(Transaction.transaction_date >= date_from)
    if date_to:
        query = query.where(Transaction.transaction_date <= date_to)
    if category_id:
        query = query.where(Transaction.category_id == category_id)
    if transaction_type:
        query = query.where(Transaction.type == transaction_type)
    if search and search.strip():
        query = query.where(Transaction.description.ilike(f"%{search.strip()}%"))

    query = query.order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
    return [_to_transaction_response(item) for item in db.scalars(query)]


def get_transaction(
    db: Session,
    user_id: int,
    transaction_id: int,
) -> TransactionResponse:
    return _to_transaction_response(_get_user_transaction(db, user_id, transaction_id))


def create_transaction(
    db: Session,
    user_id: int,
    payload: TransactionCreate,
) -> TransactionCreateResponse:
    category = _validate_category_match(db, user_id, payload.category_id, payload.type)
    category_name = category.name

    transaction = Transaction(user_id=user_id, **payload.model_dump())
    db.add(transaction)
    db.commit()
    db.refresh(transaction)

    alerts = (
        check_budget_alerts(
            db,
            user_id,
            transaction.category_id,
            transaction.transaction_date,
        )
        if transaction.type == "expense"
        else []
    )
    return TransactionCreateResponse(
        transaction=_to_transaction_response(transaction, category_name=category_name),
        budget_alerts=alerts,
    )


def update_transaction(
    db: Session,
    user_id: int,
    transaction_id: int,
    payload: TransactionUpdate,
) -> TransactionResponse:
    transaction = _get_user_transaction(db, user_id, transaction_id)
    category = _validate_category_match(db, user_id, payload.category_id, payload.type)
    category_name = category.name

    for field, value in payload.model_dump().items():
        setattr(transaction, field, value)

    db.commit()
    db.refresh(transaction)
    return _to_transaction_response(transaction, category_name=category_name)


def delete_transaction(db: Session, user_id: int, transaction_id: int) -> None:
    db.delete(_get_user_transaction(db, user_id, transaction_id))
    db.commit()


def get_summary(
    db: Session,
    user_id: int,
    month: int | None,
    year: int | None,
) -> SummaryResponse:
    target_year = date.today().year if month and year is None else year
    query = (
        select(
            Category.id,
            Category.name,
            Category.color,
            Transaction.type,
            func.sum(Transaction.amount).label("total_amount"),
        )
        .join(Category, Transaction.category_id == Category.id)
        .where(Transaction.user_id == user_id)
        .group_by(Category.id, Category.name, Category.color, Transaction.type)
        .order_by(Transaction.type, func.sum(Transaction.amount).desc())
    )

    if target_year and month:
        start_date, end_date = month_date_range(month, target_year)
        query = query.where(Transaction.transaction_date.between(start_date, end_date))
    elif target_year:
        query = query.where(
            Transaction.transaction_date.between(
                date(target_year, 1, 1),
                date(target_year, 12, 31),
            )
        )

    by_category = [
        CategorySummaryItem(
            category_id=row.id,
            category_name=row.name,
            color=row.color,
            type=row.type,
            total_amount=to_money(row.total_amount),
        )
        for row in db.execute(query)
    ]

    total_income = sum(
        (item.total_amount for item in by_category if item.type == "income"),
        Decimal("0.00"),
    )
    total_expense = sum(
        (item.total_amount for item in by_category if item.type == "expense"),
        Decimal("0.00"),
    )

    return SummaryResponse(
        month=month,
        year=target_year,
        total_income=total_income,
        total_expense=total_expense,
        balance=total_income - total_expense,
        by_category=by_category,
    )