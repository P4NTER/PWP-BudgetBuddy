from datetime import date

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, User
from app.schemas import (
    BudgetResponse,
    BudgetUpsert,
    CategoryCreate,
    CategoryResponse,
    SummaryResponse,
    TransactionCreate,
    TransactionCreateResponse,
    TransactionResponse,
    TransactionType,
    TransactionUpdate,
)
from app.services.auth_service import get_current_user
from app.services.budget_service import list_budgets, upsert_budget
from app.services.category_service import create_category, list_categories
from app.services.transaction_service import (
    create_transaction,
    delete_transaction,
    get_summary,
    get_transaction,
    list_transactions,
    update_transaction,
)

router = APIRouter(prefix="/api")


@router.get("/categories", response_model=list[CategoryResponse], tags=["Categories"])
def get_categories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Category]:
    return list_categories(db, current_user.id)


@router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Categories"],
)
def add_category(
    payload: CategoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Category:
    return create_category(db, current_user.id, payload)


@router.get("/budgets", response_model=list[BudgetResponse], tags=["Budgets"])
def get_budgets(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000, le=2100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BudgetResponse]:
    return list_budgets(db, current_user.id, month, year)


@router.post("/budgets", response_model=BudgetResponse, tags=["Budgets"])
def set_budget(
    payload: BudgetUpsert,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BudgetResponse:
    return upsert_budget(db, current_user.id, payload)


@router.get(
    "/transactions",
    response_model=list[TransactionResponse],
    tags=["Transactions"],
)
def get_transactions(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    category_id: int | None = Query(default=None, gt=0),
    transaction_type: TransactionType | None = Query(default=None, alias="type"),
    search: str | None = Query(default=None, max_length=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TransactionResponse]:
    return list_transactions(
        db,
        current_user.id,
        date_from,
        date_to,
        category_id,
        transaction_type,
        search,
    )


@router.get(
    "/transactions/{transaction_id}",
    response_model=TransactionResponse,
    tags=["Transactions"],
)
def get_single_transaction(
    transaction_id: int = Path(gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    return get_transaction(db, current_user.id, transaction_id)


@router.post(
    "/transactions",
    response_model=TransactionCreateResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Transactions"],
)
def add_transaction(
    payload: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionCreateResponse:
    return create_transaction(db, current_user.id, payload)


@router.put(
    "/transactions/{transaction_id}",
    response_model=TransactionResponse,
    tags=["Transactions"],
)
def edit_transaction(
    payload: TransactionUpdate,
    transaction_id: int = Path(gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TransactionResponse:
    return update_transaction(db, current_user.id, transaction_id, payload)


@router.delete(
    "/transactions/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Transactions"],
)
def remove_transaction(
    transaction_id: int = Path(gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    delete_transaction(db, current_user.id, transaction_id)


@router.get("/summary", response_model=SummaryResponse, tags=["Summary"])
def get_financial_summary(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000, le=2100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SummaryResponse:
    return get_summary(db, current_user.id, month, year)