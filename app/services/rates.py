"""Курсы валют ЦБ РФ через requests с кешем и офлайн-фолбэком."""
from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from typing import Any

import requests

from ..config import settings

CBR_URL = "https://www.cbr.ru/scripts/XML_daily.asp"
CACHE_TTL = 6 * 60 * 60  # 6 часов
FALLBACK = {"USD": 92.5, "EUR": 100.2, "CNY": 12.7}

_cache: dict[str, Any] = {"fetched_at": 0.0, "data": None}


def _parse_cbr(xml_text: str) -> dict[str, float]:
    root = ET.fromstring(xml_text)
    wanted = {"USD", "EUR", "CNY"}
    result: dict[str, float] = {}
    for valute in root.findall("Valute"):
        code = valute.findtext("CharCode")
        if code not in wanted:
            continue
        nominal = float((valute.findtext("Nominal") or "1").replace(",", "."))
        value = float((valute.findtext("Value") or "0").replace(",", "."))
        if nominal > 0:
            result[code] = round(value / nominal, 4)
    return result


def get_rates(force: bool = False) -> dict[str, Any]:
    """Возвращает курсы USD/EUR/CNY к рублю и источник данных."""
    now = time.time()
    if not force and _cache["data"] is not None and now - _cache["fetched_at"] < CACHE_TTL:
        return _cache["data"]

    if settings.offline:
        data = {"rates": dict(FALLBACK), "source": "fallback", "note": "Офлайн-режим"}
    else:
        try:
            response = requests.get(CBR_URL, timeout=4)
            response.raise_for_status()
            text = response.content.decode("windows-1251", errors="replace")
            rates = _parse_cbr(text)
            if not rates:
                raise ValueError("В ответе ЦБ нет нужных валют")
            data = {"rates": rates, "source": "cbr", "note": "ЦБ РФ"}
        except (requests.RequestException, ValueError, ET.ParseError) as exc:
            data = {
                "rates": dict(FALLBACK),
                "source": "fallback",
                "note": f"ЦБ недоступен ({type(exc).__name__}), показаны резервные курсы",
            }

    _cache.update({"fetched_at": now, "data": data})
    return data
