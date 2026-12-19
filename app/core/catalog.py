"""Справочники: категории трат, аксессуары питомца, ежедневные задания."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    key: str
    name: str
    emoji: str
    color: str


@dataclass(frozen=True)
class Accessory:
    key: str
    name: str
    emoji: str
    slot: str
    price: int


@dataclass(frozen=True)
class DailyTask:
    key: str
    title: str
    description: str
    reward: int


CATEGORIES: tuple[Category, ...] = (
    Category("food", "Продукты", "🛒", "#3aa17e"),
    Category("cafe", "Кафе и перекусы", "🍔", "#e8894a"),
    Category("transport", "Транспорт", "🚌", "#4f8fd8"),
    Category("home", "Жильё и связь", "🏠", "#8a6fd1"),
    Category("health", "Здоровье", "💊", "#d95f76"),
    Category("fun", "Развлечения", "🎮", "#d9a62e"),
    Category("clothes", "Одежда", "👕", "#2fa3b5"),
    Category("other", "Другое", "📦", "#7b8794"),
)

CATEGORY_BY_KEY: dict[str, Category] = {c.key: c for c in CATEGORIES}

SLOT_NAMES: dict[str, str] = {
    "head": "на голову",
    "face": "на мордочку",
    "neck": "на шею",
    "side": "сбоку",
}

ACCESSORIES: tuple[Accessory, ...] = (
    Accessory("hat", "Шляпа-цилиндр", "🎩", "head", 30),
    Accessory("cap", "Кепка", "🧢", "head", 25),
    Accessory("crown", "Корона", "👑", "head", 60),
    Accessory("bow", "Бантик", "🎀", "head", 15),
    Accessory("glasses", "Солнечные очки", "🕶️", "face", 25),
    Accessory("scarf", "Тёплый шарф", "🧣", "neck", 25),
    Accessory("bell", "Колокольчик", "🔔", "neck", 15),
    Accessory("flower", "Цветок", "🌸", "side", 15),
)

ACCESSORY_BY_KEY: dict[str, Accessory] = {a.key: a for a in ACCESSORIES}

TASKS: tuple[DailyTask, ...] = (
    DailyTask("first_expense", "Первая трата", "Записать хотя бы одну трату за сегодня", 5),
    DailyTask("three_expenses", "Три траты", "Записать три траты за сегодня", 10),
    DailyTask("within_limit", "В лимите", "Потратить за сегодня больше нуля, но не больше лимита", 15),
    DailyTask("note_expense", "С заметкой", "Добавить заметку хотя бы к одной сегодняшней трате", 5),
    DailyTask("play_pet", "Время игры", "Поиграть с питомцем сегодня", 5),
)

TASK_BY_KEY: dict[str, DailyTask] = {t.key: t for t in TASKS}

FEED_COST = 5
FEED_SATIETY = 30
PLAY_JOY = 12
PLAY_SATIETY_COST = 5
DAILY_SATIETY_DECAY = 20
DAILY_JOY_DECAY = 10
DEFAULT_DAILY_LIMIT = 600.0
START_COINS = 20
