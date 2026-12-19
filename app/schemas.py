"""Pydantic-схемы для JSON API."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ExpenseIn(BaseModel):
    amount: float = Field(gt=0, le=10_000_000, description="Сумма траты в рублях")
    category: str = Field(description="Ключ категории из /api/categories")
    note: str = Field(default="", max_length=200)
    spent_at: date | None = Field(default=None, description="Дата траты, по умолчанию сегодня")


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    category: str
    note: str
    spent_at: date
    created_at: datetime


class LimitIn(BaseModel):
    daily_limit: float = Field(gt=0, le=10_000_000)


class TodayOut(BaseModel):
    date: date
    daily_limit: float
    spent: float
    remaining: float
    overspent: float
    percent: float
    state: str
    coins: int
    pet_mood: str


class ForecastOut(BaseModel):
    has_data: bool
    days_in_month: int
    remaining_days: int
    spent_this_month: float
    daily_avg: float
    forecast_avg: float
    forecast_linear: float
    slope: float
    r2: float
    month_limit: float
    over_month_limit: bool
