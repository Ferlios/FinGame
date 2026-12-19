"""Формы: добавить/удалить трату, изменить дневной лимит."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from sqlalchemy.orm import Session

from ..core.exceptions import FinPetError
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..services import finance
from ..web import redirect_with

router = APIRouter()


def _require(user: User | None):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    return None


def parse_amount(raw: str, field_name: str = "Сумма") -> float:
    text = (raw or "").strip().replace(" ", "").replace(",", ".")
    if not text:
        raise FinPetError(f"{field_name} не указана")
    try:
        return float(text)
    except ValueError as exc:
        raise FinPetError(f"{field_name}: введи число, например 450 или 450.50") from exc


@router.post("/expenses")
def create_expense(
    request: Request,
    amount: str = Form(""),
    category: str = Form(""),
    note: str = Form(""),
    spent_at: str = Form(""),
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    today = date.today()
    try:
        value = parse_amount(amount)
        day = today
        if spent_at.strip():
            try:
                day = date.fromisoformat(spent_at.strip())
            except ValueError as exc:
                raise FinPetError("Дата траты указана неверно") from exc
        _expense, status = finance.add_expense(
            db,
            user,
            amount=value,
            category=category,
            note=note,
            spent_at=day,
            today=today,
        )
    except FinPetError as exc:
        return redirect_with("/dashboard", error=str(exc))

    if status.state == "over":
        tail = f"Перерасход {status.overspent:.0f} ₽ — питомец немного расстроился."
    else:
        tail = f"До лимита осталось {max(status.remaining, 0):.0f} ₽ — питомец радуется!"
    return redirect_with("/dashboard", msg=f"Трата {value:.0f} ₽ записана. {tail}")


@router.post("/expenses/{expense_id}/delete")
def remove_expense(
    expense_id: int,
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    if finance.delete_expense(db, user, expense_id):
        return redirect_with("/dashboard", msg="Трата удалена — история обновлена")
    return redirect_with("/dashboard", error="Трата не найдена")


@router.post("/limit")
def change_limit(
    daily_limit: str = Form(""),
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    try:
        limit = parse_amount(daily_limit, "Дневной лимит")
        finance.update_limit(db, user, limit)
    except FinPetError as exc:
        return redirect_with("/dashboard", error=str(exc))
    return redirect_with(
        "/dashboard", msg=f"Новый дневной лимит — {user.daily_limit:.0f} ₽. Питомец следит за тобой!"
    )
