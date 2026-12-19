"""Формы: забота о питомце, задания, гардероб."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..core import catalog
from ..core.exceptions import FinPetError
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..services import tamagotchi
from ..web import redirect_with

router = APIRouter()


@router.post("/pet/feed")
def feed(
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    try:
        pet = tamagotchi.feed_pet(db, user, date.today())
    except FinPetError as exc:
        return redirect_with("/dashboard", error=str(exc))
    return redirect_with(
        "/dashboard",
        msg=f"Ням-ням! {pet.name}: сытость {pet.satiety}/100, радость {pet.joy}/100. Списали {catalog.FEED_COST} 🪙",
    )


@router.post("/pet/play")
def play(
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    try:
        pet = tamagotchi.play_with_pet(db, user, date.today())
    except FinPetError as exc:
        return redirect_with("/dashboard", error=str(exc))
    return redirect_with(
        "/dashboard",
        msg=f"{pet.name} наигрался и повеселел: радость {pet.joy}/100. Загляни в задания за монетками!",
    )


@router.post("/tasks/{task_key}/claim")
def claim_task(
    task_key: str,
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    try:
        reward = tamagotchi.claim_task(db, user, task_key, date.today())
    except FinPetError as exc:
        return redirect_with("/dashboard", error=str(exc))
    task = catalog.TASK_BY_KEY[task_key]
    return redirect_with(
        "/dashboard", msg=f"Задание «{task.title}» выполнено: +{reward} 🪙. Теперь монет {user.coins}!"
    )


@router.post("/shop/{accessory_key}/buy")
def buy_accessory(
    accessory_key: str,
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    try:
        item = tamagotchi.buy_accessory(db, user, accessory_key)
    except FinPetError as exc:
        return redirect_with("/shop", error=str(exc))
    return redirect_with(
        "/shop",
        msg=f"Куплено: {item.emoji} {item.name} за {item.price} 🪙. Осталось {user.coins} монет — надень обновку!",
    )


@router.post("/shop/{accessory_key}/toggle")
def toggle_accessory(
    accessory_key: str,
    user: User | None = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user is None:
        return redirect_with("/login", error="Сначала войди в аккаунт")
    try:
        equipped = tamagotchi.toggle_accessory(db, user, accessory_key)
    except FinPetError as exc:
        return redirect_with("/shop", error=str(exc))
    item = catalog.ACCESSORY_BY_KEY[accessory_key]
    if equipped:
        return redirect_with("/shop", msg=f"{item.emoji} {item.name} — теперь на питомце!")
    return redirect_with("/shop", msg=f"{item.emoji} {item.name} снят(а) и убран(а) в гардероб")
