"""Тесты доменной логики: справочники, бюджет, тик питомца."""
from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

from app.core import catalog
from app.core.budget import category_totals, day_status, month_bounds
from app.core.exceptions import FinPetError
from app.models import Pet
from app.services.tamagotchi import tick_pet

DAY = date(2026, 6, 10)


def _expense(amount: float, category: str = "food", day: date = DAY):
    return SimpleNamespace(amount=amount, category=category, spent_at=day)


def test_catalog_has_unique_keys_and_valid_slots():
    assert len({c.key for c in catalog.CATEGORIES}) == len(catalog.CATEGORIES)
    assert len({a.key for a in catalog.ACCESSORIES}) == len(catalog.ACCESSORIES)
    assert len({t.key for t in catalog.TASKS}) == len(catalog.TASKS)
    for item in catalog.ACCESSORIES:
        assert item.slot in catalog.SLOT_NAMES
        assert item.price > 0
    for task in catalog.TASKS:
        assert task.reward > 0
    assert catalog.CATEGORY_BY_KEY["food"].name == "Продукты"


def test_exceptions_share_base_class():
    for cls in (FinPetError,):
        assert issubclass(cls, Exception)
    from app.core import exceptions

    for name in ("ValidationError", "PetError", "ShopError", "TaskError"):
        assert issubclass(getattr(exceptions, name), FinPetError)


def test_day_status_states():
    empty = day_status([], 600, DAY)
    assert empty.state == "empty"
    assert empty.spent == 0
    assert empty.remaining == 600
    assert empty.overspent == 0
    assert empty.percent == 0

    within = day_status([_expense(250), _expense(350, "cafe")], 600, DAY)
    assert within.state == "within"
    assert within.spent == 600
    assert within.remaining == 0
    assert within.percent == 100

    over = day_status([_expense(500), _expense(250.5, "fun")], 600, DAY)
    assert over.state == "over"
    assert over.overspent == 150.5
    assert over.remaining == -150.5


def test_day_status_ignores_other_days():
    status = day_status([_expense(700, day=DAY - timedelta(days=1)), _expense(100)], 600, DAY)
    assert status.spent == 100
    assert status.state == "within"


def test_category_totals_sorted_and_fallback():
    items = [
        _expense(100, "cafe"),
        _expense(300, "food"),
        _expense(50, "food"),
        _expense(20, "unknown-category"),
    ]
    totals = category_totals(items)
    assert totals[0][0].key == "food"
    assert totals[0][1] == 350
    assert totals[1][0].key == "cafe"
    assert totals[-1][0].key == "other"
    assert totals[-1][1] == 20


def test_month_bounds():
    assert month_bounds(date(2026, 2, 15)) == (date(2026, 2, 1), date(2026, 2, 28))
    assert month_bounds(date(2024, 2, 1)) == (date(2024, 2, 1), date(2024, 2, 29))
    assert month_bounds(date(2026, 12, 31)) == (date(2026, 12, 1), date(2026, 12, 31))


def test_tick_pet_decays_per_missed_days():
    pet = Pet(name="Плюша", satiety=80, joy=80, last_tick_date=DAY)
    tick_pet(pet, DAY + timedelta(days=3))
    assert pet.satiety == 20
    assert pet.joy == 50
    assert pet.last_tick_date == DAY + timedelta(days=3)

    tick_pet(pet, DAY + timedelta(days=20))
    assert pet.satiety == 0
    assert pet.joy == 0

    # Повторный вызов в тот же день ничего не меняет.
    tick_pet(pet, DAY + timedelta(days=20))
    assert pet.satiety == 0
