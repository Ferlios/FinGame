"""Собственные исключения предметной области."""
from __future__ import annotations


class FinPetError(Exception):
    """Базовая ошибка приложения с человекочитаемым сообщением."""


class ValidationError(FinPetError):
    """Некорректные данные формы или API."""


class PetError(FinPetError):
    """Действие с питомцем сейчас невозможно."""


class ShopError(FinPetError):
    """Ошибка покупки или экипировки аксессуара."""


class TaskError(FinPetError):
    """Задание ещё не выполнено или уже получено."""
