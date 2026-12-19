"""Регистрация, вход и выход."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..security import hash_password, verify_password
from ..web import redirect_with, render

router = APIRouter()

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")


@router.get("/register")
def register_page(
    request: Request, user: User | None = Depends(get_current_user)
):
    if user:
        return RedirectResponse("/dashboard", status_code=303)
    return render(request, "register.html")


@router.post("/register")
def register(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    password2: str = Form(...),
    db: Session = Depends(get_db),
):
    username = username.strip()
    if not USERNAME_RE.fullmatch(username):
        return redirect_with(
            "/register",
            error="Логин: от 3 до 20 символов, латиница, цифры и подчёркивание",
        )
    if len(password) < 6:
        return redirect_with("/register", error="Пароль должен быть не короче 6 символов")
    if password != password2:
        return redirect_with("/register", error="Пароли не совпадают")

    existing = db.query(User).filter(User.username == username).first()
    if existing:
        return redirect_with("/register", error="Такой логин уже занят")

    user = User(username=username, password_hash=hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)

    request.session["user_id"] = user.id
    return redirect_with("/dashboard", msg="Добро пожаловать в FinGame! Тебя ждёт питомец Плюша 🐾")


@router.get("/login")
def login_page(
    request: Request, user: User | None = Depends(get_current_user)
):
    if user:
        return RedirectResponse("/dashboard", status_code=303)
    return render(request, "login.html")


@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    username = username.strip()
    user = db.query(User).filter(User.username == username).first()
    if user is None or not verify_password(password, user.password_hash):
        return redirect_with("/login", error="Неверный логин или пароль")

    request.session["user_id"] = user.id
    return redirect_with("/dashboard", msg=f"С возвращением, {user.username}! Питомец соскучился.")


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return redirect_with("/", msg="Ты вышел из аккаунта. Питомец будет ждать возвращения!")
