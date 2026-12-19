"""Шаблоны Jinja2 и вспомогательные фильтры."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from .config import TEMPLATES_DIR
from .models import User

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


def money(value: float | None) -> str:
    """1234567 -> «1 234 567», 199.5 -> «199,50»."""
    if value is None:
        return "0"
    number = float(value)
    if abs(number - round(number)) < 0.005:
        return f"{int(round(number)):,}".replace(",", " ")
    return f"{number:,.2f}".replace(",", " ").replace(".", ",")


def signed_money(value: float | None) -> str:
    if value is None:
        return "0"
    number = round(value)
    sign = "+" if number > 0 else ""
    return f"{sign}{money(number)}"


def pct(value: float | None, digits: int = 1) -> str:
    if value is None:
        return "0%"
    return f"{value:.{digits}f}%"


templates.env.filters["money"] = money
templates.env.filters["signed_money"] = signed_money
templates.env.filters["pct"] = pct


def redirect_with(
    url: str, msg: str | None = None, error: str | None = None
) -> RedirectResponse:
    """Редирект с flash-сообщением в query-параметрах."""
    params: dict[str, str] = {}
    if msg:
        params["msg"] = msg
    if error:
        params["error"] = error
    target = f"{url}?{urlencode(params)}" if params else url
    return RedirectResponse(target, status_code=303)


def render(
    request: Request,
    template: str,
    user: User | None = None,
    **context: Any,
):
    """Единая точка рендера: подставляет request, user и flash-сообщения."""
    context.setdefault("user", user)
    context.setdefault("msg", request.query_params.get("msg"))
    context.setdefault("error", request.query_params.get("error"))
    return templates.TemplateResponse(request, template, context)
