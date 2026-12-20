from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, PlainSerializer

TransactionType = Literal["income", "expense"]
BudgetStatus = Literal["ok", "warning", "exceeded"]

MoneyAmount = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
JsonDecimal = Annotated[
    Decimal,
    PlainSerializer(lambda value: round(float(value), 2), return_type=float, when_used="json"),
]


class UserRegister(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=6, max_length=72)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    username: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class CategoryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    type: TransactionType
    color: str = Field(default="#6B7280", pattern=r"^#[0-9A-Fa-f]{6}$")


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    type: TransactionType
    color: str


class BudgetAlert(BaseModel):
    scope: Literal["general", "category"]
    category_id: int | None
    category_name: str | None
    month: int
    year: int
    limit_amount: JsonDecimal
    spent_amount: JsonDecimal
    usage_percent: float
    status: BudgetStatus
    message: str


class BudgetUpsert(BaseModel):
    category_id: int | None = Field(default=None, gt=0)
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2000, le=2100)
    limit_amount: MoneyAmount


class BudgetResponse(BaseModel):
    id: int
    category_id: int | None
    category_name: str | None
    month: int
    year: int
    limit_amount: JsonDecimal
    spent_amount: JsonDecimal
    remaining_amount: JsonDecimal
    usage_percent: float
    status: BudgetStatus


class TransactionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    category_id: int = Field(gt=0)
    amount: MoneyAmount
    type: TransactionType
    description: str = Field(default="", max_length=255)
    transaction_date: date


class TransactionUpdate(TransactionCreate):
    pass


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category_id: int
    category_name: str | None = None
    amount: JsonDecimal
    type: TransactionType
    description: str
    transaction_date: date
    created_at: datetime


class TransactionCreateResponse(BaseModel):
    transaction: TransactionResponse
    budget_alerts: list[BudgetAlert] = Field(default_factory=list)


class CategorySummaryItem(BaseModel):
    category_id: int
    category_name: str
    color: str
    type: TransactionType
    total_amount: JsonDecimal


class SummaryResponse(BaseModel):
    month: int | None
    year: int | None
    total_income: JsonDecimal
    total_expense: JsonDecimal
    balance: JsonDecimal
    by_category: list[CategorySummaryItem]