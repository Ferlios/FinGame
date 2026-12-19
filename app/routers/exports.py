"""Экспорт истории трат в CSV и JSON."""
from __future__ import annotations

import csv
import io
from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from ..core.catalog import CATEGORY_BY_KEY
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..services.finance import all_expenses
from ..web import redirect_with

router = APIRouter()


@router.get("/export/expenses.csv")
def export_csv(
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["id", "date", "category_key", "category", "amount", "note"])
    for expense in all_expenses(db, user):
        category = CATEGORY_BY_KEY.get(expense.category, CATEGORY_BY_KEY["other"])
        writer.writerow(
            [
                expense.id,
                expense.spent_at.isoformat(),
                expense.category,
                category.name,
                f"{expense.amount:.2f}",
                expense.note,
            ]
        )
    content = "\ufeff" + buffer.getvalue()
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="fingame_expenses.csv"'},
    )


@router.get("/export/expenses.json")
def export_json(
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    payload = {
        "exported_at": datetime.now(UTC).isoformat(),
        "username": user.username,
        "daily_limit": user.daily_limit,
        "coins": user.coins,
        "expenses": [
            {
                "id": e.id,
                "spent_at": e.spent_at.isoformat(),
                "category": e.category,
                "category_name": CATEGORY_BY_KEY.get(e.category, CATEGORY_BY_KEY["other"]).name,
                "amount": e.amount,
                "note": e.note,
            }
            for e in all_expenses(db, user)
        ],
    }
    response = JSONResponse(payload, media_type="application/json; charset=utf-8")
    response.headers["Content-Disposition"] = 'attachment; filename="fingame_expenses.json"'
    return response
