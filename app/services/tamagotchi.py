"""Забота о питомце, ежедневные задания, монеты и гардероб."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from ..core import catalog
from ..core.budget import DayStatus, day_status
from ..core.exceptions import PetError, ShopError, TaskError
from ..models import Expense, OwnedAccessory, Pet, TaskClaim, User


def ensure_pet(db: Session, user: User, today: date | None = None) -> Pet:
    """Возвращает питомца пользователя, создавая его при первом обращении."""
    today = today or date.today()
    pet = user.pet
    if pet is None:
        pet = Pet(
            user_id=user.id,
            name="Плюша",
            satiety=80,
            joy=80,
            last_tick_date=today,
        )
        db.add(pet)
        db.flush()
        user.pet = pet
    return pet


def tick_pet(pet: Pet, today: date) -> None:
    """Снижает сытость и радость за каждый пропущенный день."""
    if pet.last_tick_date and today > pet.last_tick_date:
        days = (today - pet.last_tick_date).days
        pet.satiety = max(0, pet.satiety - catalog.DAILY_SATIETY_DECAY * days)
        pet.joy = max(0, pet.joy - catalog.DAILY_JOY_DECAY * days)
        pet.last_tick_date = today


def mood_of(pet: Pet, status: DayStatus) -> str:
    """Настроение питомца: happy / neutral / sad."""
    if status.state == "over":
        return "sad"
    if pet.satiety < 25 or pet.joy < 25:
        return "sad"
    if status.state == "within" and pet.satiety >= 50 and pet.joy >= 50:
        return "happy"
    return "neutral"


def pet_view(pet: Pet, status: DayStatus) -> dict[str, str]:
    """Подпись, фраза и эмоция для карточки питомца."""
    mood = mood_of(pet, status)
    if status.state == "over":
        return {
            "mood": mood,
            "label": "Огорчён перерасходом",
            "quote": f"Ой-ой… перерасход {status.overspent:.0f} ₽. Давай завтра уложимся в лимит!",
        }
    if pet.satiety < 25:
        return {
            "mood": mood,
            "label": "Проголодался",
            "quote": "Хочу кушать… Покорми меня, пожалуйста.",
        }
    if pet.joy < 25:
        return {
            "mood": mood,
            "label": "Грустит",
            "quote": "Со мной давно не играли… Поиграй со мной!",
        }
    if mood == "happy":
        return {
            "mood": mood,
            "label": "Счастлив",
            "quote": "Ура! Ты в лимите, а я доволен и горжусь тобой!",
        }
    if status.state == "within":
        return {
            "mood": mood,
            "label": "Доволен",
            "quote": "Ты в лимите! Покорми или поиграй со мной, чтобы я засиял.",
        }
    return {
        "mood": mood,
        "label": "Ждёт записей",
        "quote": "Запиши первую трату за сегодня — и я порадуюсь твоему контролю!",
    }


def apply_budget_reaction(db: Session, user: User, status: DayStatus, today: date) -> str:
    """Реакция питомца на новую трату: радость в лимите, грусть при перерасходе."""
    pet = ensure_pet(db, user, today)
    tick_pet(pet, today)
    if status.state == "over":
        pet.joy = max(0, pet.joy - 5)
        return "sad"
    if status.state == "within":
        pet.joy = min(100, pet.joy + 3)
        return "happy"
    return "neutral"


def feed_pet(db: Session, user: User, today: date | None = None) -> Pet:
    """Покормить питомца за виртуальные монеты."""
    today = today or date.today()
    pet = ensure_pet(db, user, today)
    tick_pet(pet, today)
    if pet.satiety >= 100:
        raise PetError("Питомец уже сыт — корм не поместится!")
    if user.coins < catalog.FEED_COST:
        raise PetError(
            f"Не хватает монет: корм стоит {catalog.FEED_COST} 🪙. Выполни задания!"
        )
    user.coins -= catalog.FEED_COST
    pet.satiety = min(100, pet.satiety + catalog.FEED_SATIETY)
    pet.joy = min(100, pet.joy + 5)
    db.commit()
    db.refresh(pet)
    return pet


def play_with_pet(db: Session, user: User, today: date | None = None) -> Pet:
    """Поиграть с питомцем — раз в день, бесплатно."""
    today = today or date.today()
    pet = ensure_pet(db, user, today)
    tick_pet(pet, today)
    if pet.last_play_date == today:
        raise PetError("Питомец уже наигрался сегодня — приходи завтра!")
    pet.joy = min(100, pet.joy + catalog.PLAY_JOY)
    pet.satiety = max(0, pet.satiety - catalog.PLAY_SATIETY_COST)
    pet.last_play_date = today
    db.commit()
    db.refresh(pet)
    return pet


def _today_expenses(db: Session, user: User, today: date) -> list[Expense]:
    return (
        db.query(Expense)
        .filter(Expense.user_id == user.id, Expense.spent_at == today)
        .all()
    )


def _task_done(task_key: str, expenses: list[Expense], status: DayStatus, pet: Pet, today: date) -> bool:
    count = len(expenses)
    if task_key == "first_expense":
        return count >= 1
    if task_key == "three_expenses":
        return count >= 3
    if task_key == "within_limit":
        return status.state == "within"
    if task_key == "note_expense":
        return any(e.note.strip() for e in expenses)
    if task_key == "play_pet":
        return pet.last_play_date == today
    return False


def _task_progress(task_key: str, expenses: list[Expense], status: DayStatus, pet: Pet, today: date) -> str:
    count = len(expenses)
    if task_key == "first_expense":
        return f"{min(count, 1)}/1 трата"
    if task_key == "three_expenses":
        return f"{min(count, 3)}/3 траты"
    if task_key == "within_limit":
        if status.spent <= 0:
            return "Сегодня ещё нет трат"
        if status.state == "over":
            return f"Потрачено {status.spent:.0f} из {status.limit:.0f} ₽ — перерасход"
        return f"Потрачено {status.spent:.0f} из {status.limit:.0f} ₽ — отлично!"
    if task_key == "note_expense":
        return f"{sum(1 for e in expenses if e.note.strip())} трат с заметкой"
    if task_key == "play_pet":
        return "Уже поиграли сегодня" if pet.last_play_date == today else "Ещё не играли"
    return ""


def tasks_status(db: Session, user: User, today: date | None = None) -> list[dict]:
    """Список ежедневных заданий с прогрессом и статусом награды."""
    today = today or date.today()
    pet = ensure_pet(db, user, today)
    tick_pet(pet, today)
    expenses = _today_expenses(db, user, today)
    status = day_status(expenses, user.daily_limit, today)
    claimed_keys = {
        claim.task_key
        for claim in db.query(TaskClaim)
        .filter(TaskClaim.user_id == user.id, TaskClaim.claim_date == today)
        .all()
    }
    result = []
    for task in catalog.TASKS:
        done = _task_done(task.key, expenses, status, pet, today)
        result.append(
            {
                "key": task.key,
                "title": task.title,
                "description": task.description,
                "reward": task.reward,
                "done": done,
                "claimed": task.key in claimed_keys,
                "progress": _task_progress(task.key, expenses, status, pet, today),
            }
        )
    return result


def claim_task(db: Session, user: User, task_key: str, today: date | None = None) -> int:
    """Получить награду монетами за выполненное задание (раз в день)."""
    today = today or date.today()
    task = catalog.TASK_BY_KEY.get(task_key)
    if task is None:
        raise TaskError("Неизвестное задание")
    info = next(t for t in tasks_status(db, user, today) if t["key"] == task_key)
    if not info["done"]:
        raise TaskError("Задание ещё не выполнено")
    if info["claimed"]:
        raise TaskError("Награда за это задание уже получена сегодня")
    db.add(TaskClaim(user_id=user.id, task_key=task_key, claim_date=today, reward=task.reward))
    user.coins += task.reward
    db.commit()
    return task.reward


def buy_accessory(db: Session, user: User, accessory_key: str) -> catalog.Accessory:
    """Купить аксессуар за монеты."""
    item = catalog.ACCESSORY_BY_KEY.get(accessory_key)
    if item is None:
        raise ShopError("Такого аксессуара нет в магазине")
    owned = (
        db.query(OwnedAccessory)
        .filter(OwnedAccessory.user_id == user.id, OwnedAccessory.accessory_key == accessory_key)
        .first()
    )
    if owned:
        raise ShopError("Этот аксессуар уже есть в гардеробе")
    if user.coins < item.price:
        raise ShopError(
            f"Не хватает {item.price - user.coins} 🪙 — выполняй задания и записывай траты!"
        )
    user.coins -= item.price
    db.add(OwnedAccessory(user_id=user.id, accessory_key=accessory_key, equipped=False))
    db.commit()
    return item


def toggle_accessory(db: Session, user: User, accessory_key: str) -> bool:
    """Надеть или снять купленный аксессуар. Возвращает новое состояние equipped."""
    item = catalog.ACCESSORY_BY_KEY.get(accessory_key)
    if item is None:
        raise ShopError("Такого аксессуара нет в магазине")
    owned_items = db.query(OwnedAccessory).filter(OwnedAccessory.user_id == user.id).all()
    target = next((o for o in owned_items if o.accessory_key == accessory_key), None)
    if target is None:
        raise ShopError("Сначала купи этот аксессуар")
    if target.equipped:
        target.equipped = False
        db.commit()
        return False
    for owned in owned_items:
        other = catalog.ACCESSORY_BY_KEY.get(owned.accessory_key)
        if owned.equipped and other and other.slot == item.slot:
            owned.equipped = False
    target.equipped = True
    db.commit()
    return True


def equipped_map(db: Session, user: User) -> dict[str, catalog.Accessory]:
    """Слот -> надетый аксессуар."""
    owned = db.query(OwnedAccessory).filter(OwnedAccessory.user_id == user.id).all()
    equipped: dict[str, catalog.Accessory] = {}
    for item in owned:
        accessory = catalog.ACCESSORY_BY_KEY.get(item.accessory_key)
        if accessory and item.equipped:
            equipped[accessory.slot] = accessory
    return equipped


def owned_keys(db: Session, user: User) -> set[str]:
    rows = db.query(OwnedAccessory).filter(OwnedAccessory.user_id == user.id).all()
    return {row.accessory_key for row in rows}
