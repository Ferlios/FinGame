"""HTML-страницы: главная, кабинет, аналитика, гардероб, правила."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..analytics.charts import category_chart, daily_chart
from ..analytics.report import analyze_expenses, build_insights, forecast_month
from ..config import settings
from ..core import catalog
from ..database import get_db
from ..dependencies import get_current_user
from ..models import Expense, User
from ..services import tamagotchi
from ..services.finance import all_expenses, list_expenses, today_status
from ..services.rates import get_rates
from ..web import render

router = APIRouter()

PERIOD_OPTIONS = [
    (7, "7 дней"),
    (30, "30 дней"),
    (90, "90 дней"),
    (0, "Всё время"),
]


def _redirect_login() -> RedirectResponse:
    return RedirectResponse("/login", status_code=303)


@router.get("/favicon.ico", include_in_schema=False)
def favicon():
    return RedirectResponse("/static/favicon.svg", status_code=308)


@router.get("/")
def index(request: Request, user: User | None = Depends(get_current_user)):
    demo_mood = "happy"
    return render(request, "index.html", user=user, demo_mood=demo_mood)


@router.get("/about")
def about(request: Request, user: User | None = Depends(get_current_user)):
    return render(
        request,
        "about.html",
        user=user,
        tasks=catalog.TASKS,
        accessories=catalog.ACCESSORIES,
        slot_names=catalog.SLOT_NAMES,
    )


@router.get("/dashboard")
def dashboard(
    request: Request,
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return _redirect_login()
    today = date.today()
    pet = tamagotchi.ensure_pet(db, user, today)
    tamagotchi.tick_pet(pet, today)
    db.commit()
    db.refresh(pet)

    status = today_status(db, user, today)
    pet_info = tamagotchi.pet_view(pet, status)
    tasks = tamagotchi.tasks_status(db, user, today)
    today_expenses = (
        db.query(Expense)
        .filter(Expense.user_id == user.id, Expense.spent_at == today)
        .order_by(Expense.id.desc())
        .all()
    )
    history = list_expenses(db, user, limit=20)
    equipped = tamagotchi.equipped_map(db, user)
    month_start = today.replace(day=1)
    month_expenses = [
        e for e in all_expenses(db, user) if e.spent_at >= month_start
    ]
    month_analysis = analyze_expenses(month_expenses, user.daily_limit, today)
    month_categories = month_analysis["categories"]

    return render(
        request,
        "dashboard.html",
        user=user,
        today=today,
        pet=pet,
        pet_info=pet_info,
        equipped=equipped,
        status=status,
        today_expenses=today_expenses,
        tasks=tasks,
        history=history,
        month_categories=month_categories,
        month_total=month_analysis["total"],
        categories=catalog.CATEGORIES,
        category_map=catalog.CATEGORY_BY_KEY,
    )


@router.get("/analytics")
def analytics(
    request: Request,
    period: str = "30",
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return _redirect_login()
    allowed = {str(p) for p, _ in PERIOD_OPTIONS}
    if period not in allowed:
        period = "30"
    period_days = int(period)
    today = date.today()
    expenses = all_expenses(db, user)
    analysis = analyze_expenses(
        expenses, user.daily_limit, today, period_days=period_days or None
    )
    forecast = forecast_month(expenses, user.daily_limit, today)
    insights = build_insights(analysis, forecast)
    charts = {
        "category": category_chart(analysis["categories"]),
        "daily": daily_chart(analysis["daily_series"], user.daily_limit),
    }
    return render(
        request,
        "analytics.html",
        user=user,
        today=today,
        analysis=analysis,
        forecast=forecast,
        insights=insights,
        charts=charts,
        period=period,
        period_options=PERIOD_OPTIONS,
        rates=get_rates(),
    )


@router.get("/shop")
def shop(
    request: Request,
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return _redirect_login()
    today = date.today()
    pet = tamagotchi.ensure_pet(db, user, today)
    tamagotchi.tick_pet(pet, today)
    db.commit()
    db.refresh(pet)
    status = today_status(db, user, today)
    owned = tamagotchi.owned_keys(db, user)
    equipped = {
        key: True
        for key in (
            a.key
            for a in tamagotchi.equipped_map(db, user).values()
        )
    }
    items = [
        {
            "accessory": item,
            "owned": item.key in owned,
            "equipped": item.key in equipped,
            "affordable": user.coins >= item.price,
        }
        for item in tamagotchi.catalog.ACCESSORIES
    ]
    return render(
        request,
        "shop.html",
        user=user,
        pet=pet,
        pet_info=tamagotchi.pet_view(pet, status),
        equipped=tamagotchi.equipped_map(db, user),
        items=items,
        slot_names=tamagotchi.catalog.SLOT_NAMES,
        feed_cost=tamagotchi.catalog.FEED_COST,
        app_name=settings.app_name,
    )
