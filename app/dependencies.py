"""Общие FastAPI-зависимости."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .database import get_db
from .models import User


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> User | None:
    """Пользователь из cookie-сессии или ``None``."""
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.get(User, int(user_id))


def require_user(
    user: User | None = Depends(get_current_user),
) -> User:
    """Зависимость для защищённых JSON-эндпоинтов."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Требуется авторизация",
        )
    return user
