"""Настройки приложения.

Все параметры можно переопределить переменными окружения — это удобно
для локального запуска, тестов и деплоя на хостинг.
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
TEMPLATES_DIR = BASE_DIR / "app" / "templates"
STATIC_DIR = BASE_DIR / "app" / "static"

DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings:
    """Простое хранилище настроек без лишних зависимостей."""

    app_name: str = "FinGame"
    secret_key: str = os.getenv("SECRET_KEY", "fingame-dev-secret-change-me")
    database_url: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{DATA_DIR / 'fingame.db'}"
    )
    offline: bool = os.getenv("FINGAME_OFFLINE", "0") == "1"
    session_max_age: int = 60 * 60 * 24 * 30  # 30 дней


settings = Settings()
