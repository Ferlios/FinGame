"""Создаёт демо-аккаунт demo / demo123 с историей трат, питомцем и гардеробом.

Запуск из корня проекта:
    python scripts/seed_demo.py

Скрипт идемпотентен: если пользователь demo уже есть, он пересоздаётся.
"""
from __future__ import annotations

import random
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import catalog  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import Expense, OwnedAccessory, Pet, User  # noqa: E402
from app.security import hash_password  # noqa: E402

RANDOM_SEED = 42
HISTORY_DAYS = 45

CATEGORY_WEIGHTS = {
    "food": (0.30, 150, 480),
    "cafe": (0.20, 120, 420),
    "transport": (0.14, 60, 220),
    "home": (0.09, 250, 650),
    "fun": (0.08, 200, 850),
    "health": (0.07, 200, 600),
    "clothes": (0.05, 450, 1400),
    "other": (0.07, 100, 380),
}

NOTES = {
    "food": ["Продукты на неделю", "Овощи и фрукты", "Хлеб и молоко", "Ужин домой", "Закупка в супермаркете"],
    "cafe": ["Кофе с собой", "Обед в столовой", "Круассан и какао", "Бизнес-ланч", "Пицца с друзьями"],
    "transport": ["Метро и автобус", "Такси до дома", "Проездной на неделю", "Каршеринг"],
    "home": ["Интернет", "Коммуналка", "Средства для уборки", "Новая лампа"],
    "fun": ["Кино", "Настольная игра", "Концерт", "Книга", "Подписка на сервис"],
    "health": ["Витамины", "Аптека", "Стоматолог", "Анализы"],
    "clothes": ["Футболка", "Кроссовки", "Тёплый свитер", "Носки и бельё"],
    "other": ["Подарок маме", "Хозтовары", "Чехол для телефона", "Корм коту"],
}


def _today_items(rng: random.Random) -> list[dict]:
    """Три сегодняшние траты в пределах лимита 600 ₽ — чтобы демо было «в лимите»."""
    return [
        {"amount": 270.0, "category": "food", "note": "Продукты на неделю"},
        {"amount": 90.0, "category": "transport", "note": "Метро и автобус"},
        {"amount": 160.0, "category": "cafe", "note": "Кофе и круассан"},
    ]


def _history_items(rng: random.Random, day: date) -> list[dict]:
    categories = list(CATEGORY_WEIGHTS)
    weights = [CATEGORY_WEIGHTS[c][0] for c in categories]
    count = rng.choices([1, 2, 3, 4], weights=[0.15, 0.4, 0.32, 0.13])[0]
    items: list[dict] = []
    for _ in range(count):
        category = rng.choices(categories, weights=weights)[0]
        _w, low, high = CATEGORY_WEIGHTS[category]
        amount = round(rng.uniform(low, high), 0)
        # Иногда округляем до «красивых» цен, как в жизни.
        if rng.random() < 0.45:
            amount = round(amount / 10) * 10
        note = rng.choice(NOTES[category]) if rng.random() < 0.72 else ""
        items.append({"amount": float(amount), "category": category, "note": note})
    return items


def seed() -> User:
    Base.metadata.create_all(bind=engine)
    rng = random.Random(RANDOM_SEED)
    today = date.today()

    with SessionLocal() as db:
        existing = db.query(User).filter(User.username == "demo").first()
        if existing is not None:
            db.delete(existing)
            db.commit()

        user = User(
            username="demo",
            password_hash=hash_password("demo123"),
            daily_limit=600.0,
            coins=35,
        )
        db.add(user)
        db.flush()

        rows: list[dict] = []
        for offset in range(HISTORY_DAYS, 0, -1):
            day = today - timedelta(days=offset)
            for item in _history_items(rng, day):
                rows.append({**item, "spent_at": day})
        for item in _today_items(rng):
            rows.append({**item, "spent_at": today})

        for item in rows:
            created = datetime.combine(item["spent_at"], time(hour=12), tzinfo=UTC)
            db.add(
                Expense(
                    user_id=user.id,
                    amount=item["amount"],
                    category=item["category"],
                    note=item["note"],
                    spent_at=item["spent_at"],
                    created_at=created,
                )
            )

        pet = Pet(
            user_id=user.id,
            name="Плюша",
            satiety=80,
            joy=88,
            last_tick_date=today,
            last_play_date=today - timedelta(days=1),
        )
        db.add(pet)

        for key in ("bow", "glasses", "scarf"):
            db.add(OwnedAccessory(user_id=user.id, accessory_key=key, equipped=True))

        db.commit()
        db.refresh(user)
        print(
            f"Демо-аккаунт готов: логин demo, пароль demo123. "
            f"Трат: {len(rows)}, монет: {user.coins}, лимит: {user.daily_limit:.0f} ₽/день."
        )
        print("Аксессуары:", ", ".join(catalog.ACCESSORY_BY_KEY[k].name for k in ("bow", "glasses", "scarf")))
        return user


if __name__ == "__main__":
    seed()
