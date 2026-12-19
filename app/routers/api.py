"""JSON API FinGame с автодокументацией Swagger (/docs)."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..analytics.report import analyze_expenses, build_insights, forecast_month
from ..core import catalog
from ..core.exceptions import FinPetError
from ..database import get_db
from ..dependencies import require_user
from ..models import User
from ..schemas import ExpenseIn, ExpenseOut, LimitIn, TodayOut
from ..services import finance, tamagotchi
from ..services.rates import get_rates

router = APIRouter(prefix="/api", tags=["api"])


def _bad_request(exc: FinPetError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/health")
def health():
    return {"status": "ok", "app": "FinGame"}


@router.get("/categories")
def categories():
    return [
        {"key": c.key, "name": c.name, "emoji": c.emoji, "color": c.color}
        for c in catalog.CATEGORIES
    ]


@router.get("/accessories")
def accessories():
    return [
        {
            "key": a.key,
            "name": a.name,
            "emoji": a.emoji,
            "slot": a.slot,
            "price": a.price,
        }
        for a in catalog.ACCESSORIES
    ]


@router.get("/rates")
def rates():
    return get_rates()


@router.get("/expenses", response_model=list[ExpenseOut])
def expenses(
    limit: int = Query(default=100, ge=1, le=1000),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return finance.list_expenses(db, user, limit=limit)


@router.post("/expenses", response_model=ExpenseOut, status_code=201)
def add_expense(
    payload: ExpenseIn,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        expense, _status = finance.add_expense(
            db,
            user,
            amount=payload.amount,
            category=payload.category,
            note=payload.note,
            spent_at=payload.spent_at,
        )
    except FinPetError as exc:
        raise _bad_request(exc) from exc
    return expense


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(
    expense_id: int,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if not finance.delete_expense(db, user, expense_id):
        raise HTTPException(status_code=404, detail="Трата не найдена")


@router.post("/limit", response_model=TodayOut)
def set_limit(
    payload: LimitIn,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        finance.update_limit(db, user, payload.daily_limit)
    except FinPetError as exc:
        raise _bad_request(exc) from exc
    return _today(db, user)


def _today(db: Session, user: User) -> dict:
    today = date.today()
    pet = tamagotchi.ensure_pet(db, user, today)
    tamagotchi.tick_pet(pet, today)
    db.commit()
    day_status = finance.today_status(db, user, today)
    return {
        "date": today,
        "daily_limit": user.daily_limit,
        "spent": day_status.spent,
        "remaining": round(day_status.remaining, 2),
        "overspent": round(day_status.overspent, 2),
        "percent": round(day_status.percent, 1),
        "state": day_status.state,
        "coins": user.coins,
        "pet_mood": tamagotchi.mood_of(pet, day_status),
    }


@router.get("/today", response_model=TodayOut)
def today_summary(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return _today(db, user)


@router.get("/analytics/summary")
def analytics_summary(
    period: int = Query(default=30, description="7, 30, 90 дней или 0 — всё время"),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if period not in (0, 7, 30, 90):
        raise HTTPException(status_code=400, detail="period должен быть 7, 30, 90 или 0")
    today = date.today()
    expenses = finance.all_expenses(db, user)
    analysis = analyze_expenses(expenses, user.daily_limit, today, period_days=period or None)
    forecast = forecast_month(expenses, user.daily_limit, today)
    return {
        "period_days": period,
        "analysis": analysis,
        "forecast": forecast,
        "insights": build_insights(analysis, forecast),
    }


@router.get("/tasks")
def tasks(user: User = Depends(require_user), db: Session = Depends(get_db)):
    return tamagotchi.tasks_status(db, user)


@router.post("/tasks/{task_key}/claim")
def claim_task(
    task_key: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        reward = tamagotchi.claim_task(db, user, task_key)
    except FinPetError as exc:
        raise _bad_request(exc) from exc
    return {"task": task_key, "reward": reward, "coins": user.coins}


@router.post("/pet/feed")
def feed(user: User = Depends(require_user), db: Session = Depends(get_db)):
    try:
        pet = tamagotchi.feed_pet(db, user)
    except FinPetError as exc:
        raise _bad_request(exc) from exc
    return {"satiety": pet.satiety, "joy": pet.joy, "coins": user.coins}


@router.post("/pet/play")
def play(user: User = Depends(require_user), db: Session = Depends(get_db)):
    try:
        pet = tamagotchi.play_with_pet(db, user)
    except FinPetError as exc:
        raise _bad_request(exc) from exc
    return {"satiety": pet.satiety, "joy": pet.joy}


@router.get("/shop")
def shop(
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    owned = tamagotchi.owned_keys(db, user)
    equipped = tamagotchi.equipped_map(db, user)
    return {
        "coins": user.coins,
        "equipped": {slot: a.key for slot, a in equipped.items()},
        "items": [
            {
                "key": a.key,
                "name": a.name,
                "emoji": a.emoji,
                "slot": a.slot,
                "price": a.price,
                "owned": a.key in owned,
                "equipped": any(item.key == a.key for item in equipped.values()),
            }
            for a in catalog.ACCESSORIES
        ],
    }


@router.post("/shop/{accessory_key}/buy")
def buy(
    accessory_key: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        item = tamagotchi.buy_accessory(db, user, accessory_key)
    except FinPetError as exc:
        raise _bad_request(exc) from exc
    return {"bought": item.key, "price": item.price, "coins": user.coins}


@router.post("/shop/{accessory_key}/toggle")
def toggle(
    accessory_key: str,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        equipped = tamagotchi.toggle_accessory(db, user, accessory_key)
    except FinPetError as exc:
        raise _bad_request(exc) from exc
    return {"accessory": accessory_key, "equipped": equipped}
