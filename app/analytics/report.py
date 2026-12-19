"""Анализ трат на pandas/numpy: категории, динамика, прогноз до конца месяца."""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date

import numpy as np
import pandas as pd

from ..core.budget import month_bounds
from ..core.catalog import CATEGORY_BY_KEY, Category

CATEGORY_COLUMNS = ["amount", "category", "note", "spent_at"]
PERIOD_LABELS = {7: "7 дней", 30: "30 дней", 90: "90 дней", 0: "Всё время"}


def to_frame(expenses: Iterable) -> pd.DataFrame:
    """Превращает ORM-объекты трат в DataFrame."""
    rows = [
        {
            "amount": float(e.amount),
            "category": e.category,
            "note": e.note or "",
            "spent_at": pd.Timestamp(e.spent_at),
        }
        for e in expenses
    ]
    if not rows:
        empty = pd.DataFrame(columns=CATEGORY_COLUMNS)
        empty["spent_at"] = pd.to_datetime(empty["spent_at"])
        return empty
    frame = pd.DataFrame(rows)
    frame["spent_at"] = pd.to_datetime(frame["spent_at"]).dt.normalize()
    return frame


def _category_info(key: str) -> Category:
    return CATEGORY_BY_KEY.get(key, CATEGORY_BY_KEY["other"])


def analyze_expenses(
    expenses: Iterable,
    daily_limit: float,
    today: date,
    period_days: int | None = None,
) -> dict:
    """Сводка по тратам за период: суммы, дни, категории, дневная динамика."""
    today_ts = pd.Timestamp(today)
    frame = to_frame(expenses)
    frame = frame[frame["spent_at"] <= today_ts]

    if period_days and period_days > 0:
        start_ts = today_ts - pd.Timedelta(days=period_days - 1)
        calendar_days = period_days
        frame = frame[frame["spent_at"] >= start_ts]
    else:
        start_ts = frame["spent_at"].min() if not frame.empty else today_ts
        calendar_days = max(1, (today_ts - start_ts).days + 1)

    chart_days = min(period_days or 30, 30)

    has_data = not frame.empty
    total = float(frame["amount"].sum()) if has_data else 0.0
    count = int(len(frame))

    categories: list[dict] = []
    if has_data:
        grouped = frame.groupby("category")["amount"].sum().sort_values(ascending=False)
        for key, amount in grouped.items():
            info = _category_info(str(key))
            categories.append(
                {
                    "key": info.key,
                    "name": info.name,
                    "emoji": info.emoji,
                    "color": info.color,
                    "amount": round(float(amount), 2),
                    "share": round(float(amount) / total * 100, 1) if total else 0.0,
                }
            )

    daily_totals = (
        frame.groupby(frame["spent_at"].dt.date)["amount"].sum().to_dict()
        if has_data
        else {}
    )
    active_days = len(daily_totals)
    within_days = sum(1 for value in daily_totals.values() if value <= daily_limit)
    over_days = active_days - within_days
    within_share = round(within_days / active_days * 100, 1) if active_days else 0.0

    daily_series: list[dict] = []
    for offset in range(chart_days - 1, -1, -1):
        day = (today_ts - pd.Timedelta(days=offset)).date()
        amount = round(float(daily_totals.get(day, 0.0)), 2)
        daily_series.append(
            {
                "day": day,
                "label": day.strftime("%d.%m"),
                "amount": amount,
                "over": amount > daily_limit,
            }
        )

    biggest = None
    if has_data:
        row = frame.loc[frame["amount"].idxmax()]
        info = _category_info(str(row["category"]))
        biggest = {
            "amount": round(float(row["amount"]), 2),
            "category": info.name,
            "emoji": info.emoji,
            "day": row["spent_at"].date().isoformat(),
        }

    return {
        "has_data": has_data,
        "total": round(total, 2),
        "count": count,
        "active_days": active_days,
        "calendar_days": calendar_days,
        "daily_limit": daily_limit,
        "within_days": within_days,
        "over_days": over_days,
        "within_share": within_share,
        "avg_per_active_day": round(total / active_days, 2) if active_days else 0.0,
        "avg_per_calendar_day": round(total / calendar_days, 2),
        "categories": categories,
        "top_category": categories[0] if categories else None,
        "daily_series": daily_series,
        "biggest_expense": biggest,
        "period_days": period_days or 0,
    }


def forecast_month(expenses: Iterable, daily_limit: float, today: date) -> dict:
    """Прогноз трат до конца месяца: средний темп и линейная регрессия."""
    today_ts = pd.Timestamp(today)
    first_day, last_day = month_bounds(today)
    days_in_month = last_day.day
    remaining_days = days_in_month - today.day
    month_limit = round(daily_limit * days_in_month, 2)

    frame = to_frame(expenses)
    frame = frame[frame["spent_at"] <= today_ts]
    month_start_ts = pd.Timestamp(first_day)
    month_frame = frame[frame["spent_at"] >= month_start_ts]
    spent_this_month = float(month_frame["amount"].sum()) if not month_frame.empty else 0.0
    daily_avg = spent_this_month / today.day
    forecast_avg = round(spent_this_month + daily_avg * remaining_days, 2)

    # Линейная регрессия по дневным суммам за последние 14 календарных дней.
    # Нули до самой первой траты в окно не включаем, чтобы не создавать
    # искусственный «рост» у нового пользователя.
    window_limit = 14
    recent_start = today_ts - pd.Timedelta(days=window_limit - 1)
    recent = frame[frame["spent_at"] >= recent_start]
    if recent.empty:
        window = 1
        y = np.zeros(1, dtype=float)
        slope, intercept = 0.0, 0.0
        r2 = 1.0
    else:
        first_recent = recent["spent_at"].min()
        window = int((today_ts - first_recent).days) + 1
        y = np.zeros(window, dtype=float)
        totals = recent.groupby(recent["spent_at"].dt.date)["amount"].sum().to_dict()
        for index in range(window):
            day = (today_ts - pd.Timedelta(days=window - 1 - index)).date()
            y[index] = float(totals.get(day, 0.0))
        x = np.arange(window, dtype=float)
        if window == 1:
            slope, intercept = 0.0, float(y[0])
            r2 = 1.0
        else:
            slope, intercept = np.polyfit(x, y, 1)
            predicted = slope * x + intercept
            ss_res = float(np.sum((y - predicted) ** 2))
            ss_tot = float(np.sum((y - np.mean(y)) ** 2))
            r2 = 1.0 if ss_tot == 0 else round(1 - ss_res / ss_tot, 3)

    future_x = np.arange(window, window + remaining_days, dtype=float)
    future_pred = np.clip(slope * future_x + intercept, 0.0, None)
    forecast_linear = round(spent_this_month + float(future_pred.sum()), 2)

    has_data = bool((y > 0).any() or spent_this_month > 0)
    return {
        "has_data": has_data,
        "today": today,
        "days_in_month": days_in_month,
        "remaining_days": remaining_days,
        "spent_this_month": round(spent_this_month, 2),
        "daily_avg": round(daily_avg, 2),
        "forecast_avg": forecast_avg,
        "forecast_linear": forecast_linear,
        "slope": round(float(slope), 2),
        "r2": r2,
        "month_limit": month_limit,
        "over_month_limit": forecast_avg > month_limit,
    }


def build_insights(analysis: dict, forecast: dict) -> list[str]:
    """Короткие выводы для страницы аналитики."""
    tips: list[str] = []
    top = analysis["top_category"]
    if top:
        tips.append(
            f"Основная часть бюджета уходит на «{top['name']}» — {top['share']:.0f}% "
            f"({top['amount']:.0f} ₽ за период)."
        )
    if analysis["active_days"]:
        if analysis["within_share"] >= 70:
            tips.append(
                f"Ты укладываешься в лимит в {analysis['within_share']:.0f}% дней с тратами — "
                "отличная привычка!"
            )
        else:
            tips.append(
                f"Только {analysis['within_share']:.0f}% дней с тратами уложились в лимит "
                f"{analysis['daily_limit']:.0f} ₽. Попробуй планировать крупные покупки заранее."
            )
    if forecast["has_data"]:
        if forecast["over_month_limit"]:
            tips.append(
                f"При текущем темпе месяц выйдет за ориентир на "
                f"{forecast['forecast_avg'] - forecast['month_limit']:.0f} ₽."
            )
        else:
            tips.append(
                f"При текущем темпе ты уложишься в месячный ориентир "
                f"{forecast['month_limit']:.0f} ₽."
            )
    return tips
