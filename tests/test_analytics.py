"""Тесты аналитики на pandas/numpy и графиков matplotlib."""
from __future__ import annotations

import base64
from datetime import date, timedelta
from types import SimpleNamespace

from app.analytics.charts import category_chart, daily_chart
from app.analytics.report import analyze_expenses, build_insights, forecast_month
from app.config import settings
from app.services import rates

TODAY = date(2026, 6, 10)


def _e(amount: float, category: str, day: date, note: str = ""):
    return SimpleNamespace(amount=amount, category=category, note=note, spent_at=day)


def test_analyze_expenses_breakdown_and_top_category():
    expenses = [
        _e(300, "food", TODAY),
        _e(350, "food", TODAY - timedelta(days=1)),
        _e(500, "cafe", TODAY - timedelta(days=2)),
        _e(100, "transport", TODAY - timedelta(days=2)),
    ]
    result = analyze_expenses(expenses, 600, TODAY, period_days=30)
    assert result["has_data"] is True
    assert result["total"] == 1250
    assert result["count"] == 4
    assert result["active_days"] == 3
    assert result["within_days"] == 3  # 300, 350 и 500+100=600 — все в лимите
    assert result["over_days"] == 0
    assert result["top_category"]["key"] == "food"
    assert result["top_category"]["amount"] == 650
    assert result["top_category"]["share"] == 52.0
    assert result["categories"][0]["key"] == "food"
    assert sum(c["amount"] for c in result["categories"]) == 1250
    assert result["biggest_expense"]["amount"] == 500
    assert result["biggest_expense"]["category"] == "Кафе и перекусы"


def test_analyze_expenses_detects_over_limit_days():
    expenses = [
        _e(300, "food", TODAY),
        _e(900, "fun", TODAY - timedelta(days=1)),
        _e(601, "cafe", TODAY - timedelta(days=2)),
        _e(150, "food", TODAY - timedelta(days=2)),
    ]
    result = analyze_expenses(expenses, 600, TODAY, period_days=7)
    assert result["active_days"] == 3
    assert result["within_days"] == 1
    assert result["over_days"] == 2
    assert result["within_share"] == 33.3
    assert len(result["daily_series"]) == 7
    over_days = [d for d in result["daily_series"] if d["over"]]
    assert len(over_days) == 2
    assert result["avg_per_active_day"] == 650.33
    assert result["avg_per_calendar_day"] == 278.71


def test_period_filter_excludes_old_and_future_expenses():
    expenses = [
        _e(100, "food", TODAY),
        _e(999, "fun", TODAY - timedelta(days=20)),
        _e(555, "cafe", TODAY + timedelta(days=1)),
    ]
    week = analyze_expenses(expenses, 600, TODAY, period_days=7)
    assert week["total"] == 100
    month = analyze_expenses(expenses, 600, TODAY, period_days=30)
    assert month["total"] == 1099
    all_time = analyze_expenses(expenses, 600, TODAY, period_days=None)
    assert all_time["total"] == 1099
    assert all_time["has_data"] is True


def test_analyze_empty_expenses():
    result = analyze_expenses([], 600, TODAY, period_days=30)
    assert result["has_data"] is False
    assert result["total"] == 0
    assert result["top_category"] is None
    assert result["within_share"] == 0
    assert result["biggest_expense"] is None
    assert len(result["daily_series"]) == 30
    assert all(item["amount"] == 0 for item in result["daily_series"])


def test_forecast_flat_spending_matches_average():
    expenses = [_e(500, "food", TODAY - timedelta(days=offset)) for offset in range(10)]
    forecast = forecast_month(expenses, 600, TODAY)  # 10 июня, 30 дней в месяце
    assert forecast["has_data"] is True
    assert forecast["days_in_month"] == 30
    assert forecast["remaining_days"] == 20
    assert forecast["spent_this_month"] == 5000
    assert forecast["daily_avg"] == 500
    assert forecast["forecast_avg"] == 15000
    assert abs(forecast["forecast_linear"] - 15000) < 0.01
    assert forecast["month_limit"] == 18000
    assert forecast["over_month_limit"] is False
    assert 0 <= forecast["r2"] <= 1


def test_forecast_growing_trend_and_over_limit():
    today = date(2026, 6, 20)
    expenses = []
    for offset in range(14):
        day = today - timedelta(days=13 - offset)
        expenses.append(_e(500 + offset * 80, "fun", day))
    forecast = forecast_month(expenses, 600, today)
    assert forecast["forecast_linear"] > forecast["forecast_avg"]
    assert forecast["slope"] > 0
    assert forecast["over_month_limit"] is True
    assert forecast["r2"] > 0.9


def test_forecast_empty():
    forecast = forecast_month([], 600, TODAY)
    assert forecast["has_data"] is False
    assert forecast["spent_this_month"] == 0
    assert forecast["forecast_avg"] == 0
    assert forecast["forecast_linear"] == 0
    assert forecast["over_month_limit"] is False


def test_build_insights_with_and_without_data():
    expenses = [_e(700, "cafe", TODAY), _e(100, "food", TODAY - timedelta(days=1))]
    analysis = analyze_expenses(expenses, 600, TODAY, period_days=30)
    forecast = forecast_month(expenses, 600, TODAY)
    tips = build_insights(analysis, forecast)
    assert any("Кафе и перекусы" in tip for tip in tips)
    assert any("50%" in tip for tip in tips)
    assert any("ориентир" in tip for tip in tips)
    empty_analysis = analyze_expenses([], 600, TODAY)
    empty_forecast = forecast_month([], 600, TODAY)
    assert build_insights(empty_analysis, empty_forecast) == []


def _is_png(data: str) -> bool:
    raw = base64.b64decode(data)
    return raw.startswith(b"\x89PNG\r\n\x1a\n")


def test_charts_return_png_base64():
    analysis = analyze_expenses(
        [_e(300, "food", TODAY), _e(900, "cafe", TODAY - timedelta(days=1))],
        600,
        TODAY,
        period_days=7,
    )
    cat_png = category_chart(analysis["categories"])
    daily_png = daily_chart(analysis["daily_series"], 600)
    assert cat_png and _is_png(cat_png)
    assert daily_png and _is_png(daily_png)


def test_charts_empty_cases():
    assert category_chart([]) is None
    zero_series = [{"day": TODAY, "label": "10.06", "amount": 0, "over": False}]
    assert daily_chart(zero_series, 600) is None
    assert daily_chart([], 600) is None


def test_rates_offline_fallback(monkeypatch):
    monkeypatch.setattr(settings, "offline", True)
    data = rates.get_rates(force=True)
    assert data["source"] == "fallback"
    assert set(data["rates"]) == {"USD", "EUR", "CNY"}
    assert all(rate > 0 for rate in data["rates"].values())


def test_parse_cbr_xml():
    xml = """<ValCurs Date="10.06.2026" name="Foreign Currency Market">
      <Valute ID="R01235"><NumCode>840</NumCode><CharCode>USD</CharCode><Nominal>1</Nominal><Name>Доллар США</Name><Value>92,5843</Value></Valute>
      <Valute ID="R01239"><NumCode>978</NumCode><CharCode>EUR</CharCode><Nominal>1</Nominal><Name>Евро</Name><Value>100,1240</Value></Valute>
      <Valute ID="R01375"><NumCode>156</NumCode><CharCode>CNY</CharCode><Nominal>10</Nominal><Name>Юань</Name><Value>127,5000</Value></Valute>
      <Valute ID="R01720"><NumCode>980</NumCode><CharCode>UAH</CharCode><Nominal>10</Nominal><Name>Гривна</Name><Value>25,0000</Value></Valute>
    </ValCurs>"""
    parsed = rates._parse_cbr(xml)
    assert parsed == {"USD": 92.5843, "EUR": 100.124, "CNY": 12.75}
