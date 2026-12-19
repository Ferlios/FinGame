"""Тесты JSON API: авторизация, CRUD трат, питомец, магазин, аналитика."""
from __future__ import annotations

from datetime import date, timedelta


def test_public_endpoints(client):
    assert client.get("/api/health").json()["status"] == "ok"
    categories = client.get("/api/categories").json()
    assert {c["key"] for c in categories} >= {"food", "cafe", "transport", "other"}
    accessories = client.get("/api/accessories").json()
    assert len(accessories) == 8
    rates = client.get("/api/rates").json()
    assert rates["source"] in {"cbr", "fallback"}
    assert "USD" in rates["rates"]


def test_protected_endpoints_require_login(client):
    assert client.get("/api/today").status_code == 401
    assert client.get("/api/expenses").status_code == 401
    assert client.post("/api/expenses", json={"amount": 100, "category": "food"}).status_code == 401
    assert client.get("/api/tasks").status_code == 401
    assert client.post("/api/tasks/first_expense/claim").status_code == 401
    assert client.get("/api/shop").status_code == 401
    assert client.post("/api/pet/feed").status_code == 401
    assert client.post("/api/pet/play").status_code == 401
    assert client.get("/api/analytics/summary").status_code == 401
    assert client.post("/api/limit", json={"daily_limit": 500}).status_code == 401


def test_expenses_crud_api(registered_client):
    created = registered_client.post(
        "/api/expenses",
        json={"amount": 320.5, "category": "food", "note": "продукты"},
    )
    assert created.status_code == 201
    expense = created.json()
    assert expense["amount"] == 320.5
    assert expense["spent_at"] == date.today().isoformat()
    assert expense["note"] == "продукты"

    listed = registered_client.get("/api/expenses").json()
    assert len(listed) == 1
    assert listed[0]["id"] == expense["id"]

    today = registered_client.get("/api/today").json()
    assert today["spent"] == 320.5
    assert today["state"] == "within"

    deleted = registered_client.delete(f"/api/expenses/{expense['id']}")
    assert deleted.status_code == 204
    assert registered_client.get("/api/expenses").json() == []
    assert registered_client.delete("/api/expenses/999").status_code == 404


def test_expenses_api_validation(registered_client):
    negative = registered_client.post("/api/expenses", json={"amount": -5, "category": "food"})
    assert negative.status_code == 422
    bad_category = registered_client.post("/api/expenses", json={"amount": 100, "category": "nope"})
    assert bad_category.status_code == 400
    assert "Неизвестная категория" in bad_category.json()["detail"]
    future = (date.today() + timedelta(days=1)).isoformat()
    future_resp = registered_client.post(
        "/api/expenses", json={"amount": 100, "category": "food", "spent_at": future}
    )
    assert future_resp.status_code == 400
    assert "будущую дату" in future_resp.json()["detail"]
    long_note = registered_client.post(
        "/api/expenses", json={"amount": 100, "category": "food", "note": "x" * 201}
    )
    assert long_note.status_code == 422


def test_limit_and_today_api(registered_client):
    updated = registered_client.post("/api/limit", json={"daily_limit": 900})
    assert updated.status_code == 200
    assert updated.json()["daily_limit"] == 900
    assert updated.json()["remaining"] == 900
    bad = registered_client.post("/api/limit", json={"daily_limit": 0})
    assert bad.status_code == 422

    registered_client.post("/api/expenses", json={"amount": 1000, "category": "fun"})
    today = registered_client.get("/api/today").json()
    assert today["state"] == "over"
    assert today["overspent"] == 100
    assert today["pet_mood"] == "sad"

    registered_client.post("/api/limit", json={"daily_limit": 1200})
    today = registered_client.get("/api/today").json()
    assert today["state"] == "within"
    assert today["remaining"] == 200


def test_analytics_summary_api(registered_client):
    registered_client.post(
        "/api/expenses",
        json={"amount": 300, "category": "food", "spent_at": date.today().isoformat()},
    )
    registered_client.post(
        "/api/expenses",
        json={"amount": 800, "category": "cafe", "spent_at": (date.today() - timedelta(days=1)).isoformat()},
    )
    response = registered_client.get("/api/analytics/summary?period=7")
    assert response.status_code == 200
    payload = response.json()
    assert payload["period_days"] == 7
    analysis = payload["analysis"]
    assert analysis["total"] == 1100
    assert analysis["top_category"]["key"] == "cafe"
    assert analysis["over_days"] == 1
    assert payload["forecast"]["spent_this_month"] >= 1100
    assert payload["insights"]
    bad = registered_client.get("/api/analytics/summary?period=13")
    assert bad.status_code == 400


def test_tasks_pet_and_shop_api(registered_client):
    registered_client.post("/api/expenses", json={"amount": 150, "category": "food", "note": "суп"})
    tasks = {t["key"]: t for t in registered_client.get("/api/tasks").json()}
    assert tasks["first_expense"]["done"] and tasks["within_limit"]["done"]

    claim = registered_client.post("/api/tasks/within_limit/claim")
    assert claim.status_code == 200
    assert claim.json()["reward"] == 15
    assert claim.json()["coins"] == 35
    again = registered_client.post("/api/tasks/within_limit/claim")
    assert again.status_code == 400
    not_done = registered_client.post("/api/tasks/three_expenses/claim")
    assert not_done.status_code == 400

    feed = registered_client.post("/api/pet/feed")
    assert feed.status_code == 200
    assert feed.json()["satiety"] == 100
    assert feed.json()["coins"] == 30
    full = registered_client.post("/api/pet/feed")
    assert full.status_code == 400
    play = registered_client.post("/api/pet/play")
    assert play.status_code == 200
    second_play = registered_client.post("/api/pet/play")
    assert second_play.status_code == 400

    # После игры можно забрать ещё 5 монет: 30 + 5 = 35.
    assert registered_client.post("/api/tasks/play_pet/claim").json()["coins"] == 35
    buy = registered_client.post("/api/shop/hat/buy")
    assert buy.status_code == 200
    assert buy.json() == {"bought": "hat", "price": 30, "coins": 5}
    assert registered_client.post("/api/shop/hat/buy").status_code == 400
    assert registered_client.post("/api/shop/crown/buy").status_code == 400
    assert registered_client.post("/api/shop/hat/toggle").json()["equipped"] is True
    shop = registered_client.get("/api/shop").json()
    assert shop["equipped"] == {"head": "hat"}
    assert registered_client.post("/api/shop/hat/toggle").json()["equipped"] is False
    assert registered_client.post("/api/shop/unknown/toggle").status_code == 400
