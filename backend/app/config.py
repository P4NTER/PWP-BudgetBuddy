from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

APP_NAME = "BudgetBuddy API"
DATABASE_URL = f"sqlite:///{(BASE_DIR / 'budgetbuddy.db').as_posix()}"
JWT_SECRET_KEY = "dev-budgetbuddy-secret-key-change-later"
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60
BUDGET_WARNING_THRESHOLD = 0.8
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:3000",
]