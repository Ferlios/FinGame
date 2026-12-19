"""Операции с тратами и дневным лимитом."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from ..core.budget import DayStatus, day_status
from ..core.catalog import CATEGORY_BY_KEY
from ..core.exceptions import ValidationError
from ..models import Expense, User
from .tamagotchi import apply_budget_reaction


def validate_amount(amount: float) -> float:
    if amount is None or amount <= 0:
        raise ValidationError("Сумма траты должна быть больше нуля")
    if amount > 10_000_000:
        raise ValidationError("Слишком большая сумма — проверь, не лишний ли ноль")
    return round(float(amount), 2)


def validate_limit(limit: float) -> float:
    if limit is None or limit <= 0:
        raise ValidationError("Дневной лимит должен быть больше нуля")
    if limit > 10_000_000:
        raise ValidationError("Слишком большой лимит")
    return round(float(limit), 2)


def add_expense(
    db: Session,
    user: User,
    *,
    amount: float,
    category: str,
    note: str = "",
    spent_at: date | None = None,
    today: date | None = None,
) -> tuple[Expense, DayStatus]:
    """Проверяет и сохраняет трату, возвращает её и статус дня."""
    today = today or date.today()
    amount = validate_amount(amount)
    if category not in CATEGORY_BY_KEY:
        raise ValidationError("Неизвестная категория траты")
    note = (note or "").strip()
    if len(note) > 200:
        raise ValidationError("Заметка не должна быть длиннее 200 символов")
    spent_at = spent_at or today
    if spent_at > today:
        raise ValidationError("Нельзя записать трату на будущую дату")

    expense = Expense(
        user_id=user.id,
        amount=amount,
        category=category,
        note=note,
        spent_at=spent_at,
    )
    db.add(expense)
    db.flush()

    today_expenses = (
        db.query(Expense)
        .filter(Expense.user_id == user.id, Expense.spent_at == today)
        .all()
    )
    status = day_status(today_expenses, user.daily_limit, today)
    apply_budget_reaction(db, user, status, today)
    db.commit()
    db.refresh(expense)
    return expense, status


def delete_expense(db: Session, user: User, expense_id: int) -> bool:
    expense = (
        db.query(Expense)
        .filter(Expense.id == expense_id, Expense.user_id == user.id)
        .first()
    )
    if expense is None:
        return False
    db.delete(expense)
    db.commit()
    return True


def update_limit(db: Session, user: User, limit: float) -> float:
    user.daily_limit = validate_limit(limit)
    db.commit()
    return user.daily_limit


def list_expenses(db: Session, user: User, limit: int = 50) -> list[Expense]:
    return (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .order_by(Expense.spent_at.desc(), Expense.id.desc())
        .limit(limit)
        .all()
    )


def all_expenses(db: Session, user: User) -> list[Expense]:
    return (
        db.query(Expense)
        .filter(Expense.user_id == user.id)
        .order_by(Expense.spent_at.asc(), Expense.id.asc())
        .all()
    )


def today_status(db: Session, user: User, today: date | None = None) -> DayStatus:
    today = today or date.today()
    expenses = (
        db.query(Expense)
        .filter(Expense.user_id == user.id, Expense.spent_at == today)
        .all()
    )
    return day_status(expenses, user.daily_limit, today)
