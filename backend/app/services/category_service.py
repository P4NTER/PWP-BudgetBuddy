from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Category
from app.schemas import CategoryCreate

DEFAULT_CATEGORIES: list[dict[str, str]] = [
    {"name": "Jedzenie", "type": "expense", "color": "#EF4444"},
    {"name": "Transport", "type": "expense", "color": "#F59E0B"},
    {"name": "Mieszkanie", "type": "expense", "color": "#6366F1"},
    {"name": "Rozrywka", "type": "expense", "color": "#EC4899"},
    {"name": "Wynagrodzenie", "type": "income", "color": "#10B981"},
]


def create_default_categories(db: Session, user_id: int) -> list[Category]:
    categories = [
        Category(
            user_id=user_id,
            name=item["name"],
            type=item["type"],
            color=item["color"],
        )
        for item in DEFAULT_CATEGORIES
    ]
    db.add_all(categories)
    return categories


def list_categories(db: Session, user_id: int) -> list[Category]:
    query = (
        select(Category)
        .where(Category.user_id == user_id)
        .order_by(Category.type, Category.name)
    )
    return list(db.scalars(query).all())


def get_user_category(db: Session, user_id: int, category_id: int) -> Category:
    category = db.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.user_id == user_id,
        )
    )
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nie znaleziono kategorii.",
        )
    return category


def create_category(db: Session, user_id: int, payload: CategoryCreate) -> Category:
    category = Category(
        user_id=user_id,
        name=payload.name,
        type=payload.type,
        color=payload.color,
    )
    db.add(category)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Kategoria o takiej nazwie i typie już istnieje.",
        )

    db.refresh(category)
    return category 