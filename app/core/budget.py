"""Чистые функции расчёта дневного и месячного бюджета."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from .catalog import CATEGORY_BY_KEY, Category


@dataclass(frozen=True)
class DayStatus:
    day: date
    limit: float
    spent: float

    @property
    def remaining(self) -> float:
        """Сколько ещё можно потратить (может быть отрицательным)."""
        return self.limit - self.spent

    @property
    def overspent(self) -> float:
        return max(0.0, self.spent - self.limit)

    @property
    def percent(self) -> float:
        if self.limit <= 0:
            return 0.0
        return min(999.0, self.spent / self.limit * 100)

    @property
    def state(self) -> str:
        if self.spent <= 0:
            return "empty"
        return "over" if self.spent > self.limit else "within"


def day_status(expenses: Iterable, limit: float, day: date) -> DayStatus:
    """Сумма трат за конкретный день и сравнение с лимитом."""
    spent = round(sum(e.amount for e in expenses if e.spent_at == day), 2)
    return DayStatus(day=day, limit=limit, spent=spent)


def category_totals(expenses: Iterable) -> list[tuple[Category, float]]:
    """Суммы по категориям, по убыванию."""
    totals: dict[str, float] = defaultdict(float)
    for item in expenses:
        totals[item.category] += item.amount
    result = [
        (CATEGORY_BY_KEY.get(key, CATEGORY_BY_KEY["other"]), round(amount, 2))
        for key, amount in totals.items()
    ]
    return sorted(result, key=lambda pair: pair[1], reverse=True)


def month_bounds(today: date) -> tuple[date, date]:
    first = today.replace(day=1)
    next_month = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first, next_month - timedelta(days=1)
