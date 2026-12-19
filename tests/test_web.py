"""Интеграционные тесты HTML-форм и страниц через TestClient."""
from __future__ import annotations

from datetime import date, timedelta


def add_expense(client, amount, category="food", note="", spent_at=""):
    return client.post(
        "/expenses",
        data={"amount": str(amount), "category": category, "note": note, "spent_at": spent_at},
        follow_redirects=True,
    )


def test_index_and_about_public(client):
    home = client.get("/")
    assert home.status_code == 200
    assert "питомец" in home.text.lower()
    assert "600" in home.text
    about = client.get("/about")
    assert about.status_code == 200
    assert "Как устроен FinGame" in about.text
    assert "Покормить" in about.text


def test_dashboard_requires_login(client):
    response = client.get("/dashboard", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    for path in ("/analytics", "/shop", "/export/expenses.csv"):
        assert client.get(path, follow_redirects=False).status_code == 303


def test_register_validation(client):
    empty = client.post(
        "/register",
        data={"username": "ab", "password": "secret1", "password2": "secret1"},
        follow_redirects=True,
    )
    assert "от 3 до 20 символов" in empty.text
    short = client.post(
        "/register",
        data={"username": "validname", "password": "123", "password2": "123"},
        follow_redirects=True,
    )
    assert "не короче 6 символов" in short.text
    mismatch = client.post(
        "/register",
        data={"username": "validname", "password": "secret1", "password2": "secret2"},
        follow_redirects=True,
    )
    assert "не совпадают" in mismatch.text
    ok = client.post(
        "/register",
        data={"username": "validname", "password": "secret1", "password2": "secret1"},
        follow_redirects=False,
    )
    assert ok.status_code == 303
    client.get("/logout", follow_redirects=True)
    duplicate = client.post(
        "/register",
        data={"username": "validname", "password": "secret1", "password2": "secret1"},
        follow_redirects=True,
    )
    assert "уже занят" in duplicate.text


def test_register_login_logout(client):
    register = client.post(
        "/register",
        data={"username": "alice", "password": "secret1", "password2": "secret1"},
        follow_redirects=True,
    )
    assert "Добро пожаловать" in register.text
    assert "Привет, alice!" in register.text
    assert client.get("/dashboard").status_code == 200
    client.get("/logout", follow_redirects=True)
    assert client.get("/dashboard", follow_redirects=False).status_code == 303

    bad = client.post("/login", data={"username": "alice", "password": "wrong"}, follow_redirects=True)
    assert "Неверный логин или пароль" in bad.text
    good = client.post("/login", data={"username": "alice", "password": "secret1"}, follow_redirects=True)
    assert "С возвращением, alice!" in good.text


def test_dashboard_initial_state(registered_client):
    page = registered_client.get("/dashboard")
    assert page.status_code == 200
    assert "Плюша" in page.text
    assert "600" in page.text
    assert "Пока ни одной траты" in page.text
    today = registered_client.get("/api/today").json()
    assert today["daily_limit"] == 600
    assert today["state"] == "empty"
    assert today["coins"] == 20
    assert today["pet_mood"] == "neutral"


def test_add_expense_updates_budget_and_pet(registered_client):
    within = add_expense(registered_client, 250, "food", "обед")
    assert within.status_code == 200
    assert "Трата 250 ₽ записана" in within.text
    assert "До лимита осталось 350 ₽" in within.text
    assert "обед" in within.text
    today = registered_client.get("/api/today").json()
    assert today["spent"] == 250
    assert today["remaining"] == 350
    assert today["state"] == "within"
    assert today["pet_mood"] == "happy"
    assert today["coins"] == 20

    over = add_expense(registered_client, "500,50", "cafe")
    assert "Перерасход 150" in over.text
    assert "расстроился" in over.text
    today = registered_client.get("/api/today").json()
    assert today["spent"] == 750.5
    assert today["state"] == "over"
    assert today["overspent"] == 150.5
    assert today["pet_mood"] == "sad"


def test_expense_validation_errors(registered_client):
    cases = [
        ("0", "food", "", "больше нуля"),
        ("-5", "food", "", "больше нуля"),
        ("abc", "food", "", "введи число"),
        ("100", "unknown", "", "Неизвестная категория"),
        ("100", "food", "2099-01-01", "будущую дату"),
        ("100", "food", "not-a-date", "Дата траты указана неверно"),
    ]
    for amount, category, day, expected in cases:
        response = add_expense(registered_client, amount, category, "", day)
        assert expected in response.text, (amount, category, day)
    assert registered_client.get("/api/expenses").json() == []


def test_variable_expense_forms_and_delete(registered_client):
    add_expense(registered_client, 100, "food", "первая", "2026-06-01")
    add_expense(registered_client, 200, "transport", "", "2026-06-02")
    items = registered_client.get("/api/expenses").json()
    assert len(items) == 2
    assert items[0]["spent_at"] == "2026-06-02"

    deleted = registered_client.post(f"/expenses/{items[0]['id']}/delete", follow_redirects=True)
    assert "Трата удалена" in deleted.text
    assert len(registered_client.get("/api/expenses").json()) == 1
    missing = registered_client.post("/expenses/9999/delete", follow_redirects=True)
    assert "не найдена" in missing.text


def test_update_daily_limit(registered_client):
    response = registered_client.post("/limit", data={"daily_limit": "1000"}, follow_redirects=True)
    assert "Новый дневной лимит — 1000 ₽" in response.text
    assert registered_client.get("/api/today").json()["daily_limit"] == 1000
    bad = registered_client.post("/limit", data={"daily_limit": "-10"}, follow_redirects=True)
    assert "должен быть больше нуля" in bad.text
    assert registered_client.get("/api/today").json()["daily_limit"] == 1000


def test_tasks_and_coins(registered_client):
    today = registered_client.get("/api/today").json()
    assert today["coins"] == 20
    # Изначально все задания не выполнены; "в лимите" без трат тоже не выполнено.
    tasks = {t["key"]: t for t in registered_client.get("/api/tasks").json()}
    assert tasks["first_expense"]["done"] is False
    assert tasks["within_limit"]["done"] is False

    add_expense(registered_client, 100, "food", "йогурт")
    add_expense(registered_client, 100, "cafe", "кофе")
    add_expense(registered_client, 100, "transport", "")
    tasks = {t["key"]: t for t in registered_client.get("/api/tasks").json()}
    for key in ("first_expense", "three_expenses", "within_limit", "note_expense"):
        assert tasks[key]["done"] is True
        assert tasks[key]["claimed"] is False
    assert tasks["play_pet"]["done"] is False

    for key, reward in (("first_expense", 5), ("three_expenses", 10), ("within_limit", 15), ("note_expense", 5)):
        response = registered_client.post(f"/tasks/{key}/claim", follow_redirects=True)
        assert f"+{reward} 🪙" in response.text
    assert registered_client.get("/api/today").json()["coins"] == 55

    again = registered_client.post("/tasks/first_expense/claim", follow_redirects=True)
    assert "уже получена" in again.text
    assert registered_client.get("/api/today").json()["coins"] == 55

    played = registered_client.post("/pet/play", follow_redirects=True)
    assert "наигрался" in played.text
    second_play = registered_client.post("/pet/play", follow_redirects=True)
    assert "уже наигрался сегодня" in second_play.text
    claim_play = registered_client.post("/tasks/play_pet/claim", follow_redirects=True)
    assert "+5 🪙" in claim_play.text
    assert registered_client.get("/api/today").json()["coins"] == 60

    # Перерасход не мешает уже полученной награде, но задание "в лимите" становится невыполненным.
    add_expense(registered_client, 500, "fun", "")
    tasks = {t["key"]: t for t in registered_client.get("/api/tasks").json()}
    assert tasks["within_limit"]["done"] is False
    assert tasks["within_limit"]["claimed"] is True


def test_feed_pet(registered_client):
    before = registered_client.get("/api/today").json()
    assert before["coins"] == 20
    fed = registered_client.post("/pet/feed", follow_redirects=True)
    assert "сытость 100/100" in fed.text.lower()
    after = registered_client.get("/api/today").json()
    assert after["coins"] == 15
    full = registered_client.post("/pet/feed", follow_redirects=True)
    assert "уже сыт" in full.text
    assert registered_client.get("/api/today").json()["coins"] == 15


def test_shop_buy_equip_and_slot_rules(registered_client):
    # Зарабатываем монеты заданиями: 20 + 5 + 10 + 15 + 5 = 55, игра +5 = 60.
    add_expense(registered_client, 100, "food", "заметка")
    add_expense(registered_client, 100, "cafe", "")
    add_expense(registered_client, 100, "transport", "")
    for key in ("first_expense", "three_expenses", "within_limit", "note_expense"):
        registered_client.post(f"/tasks/{key}/claim")
    registered_client.post("/pet/play")
    registered_client.post("/tasks/play_pet/claim")
    assert registered_client.get("/api/today").json()["coins"] == 60

    bought = registered_client.post("/shop/bow/buy", follow_redirects=True)
    assert "Куплено" in bought.text
    assert registered_client.get("/api/today").json()["coins"] == 45
    dup = registered_client.post("/shop/bow/buy", follow_redirects=True)
    assert "уже есть" in dup.text

    equipped = registered_client.post("/shop/bow/toggle", follow_redirects=True)
    assert "теперь на питомце" in equipped.text
    shop = registered_client.get("/api/shop").json()
    assert shop["equipped"] == {"head": "bow"}

    # Второй предмет в тот же слот вытесняет первый.
    registered_client.post("/shop/cap/buy")
    registered_client.post("/shop/cap/toggle")
    shop = registered_client.get("/api/shop").json()
    assert shop["equipped"]["head"] == "cap"
    assert shop["coins"] == 20

    # На шляпу за 30 монет не хватает.
    poor = registered_client.post("/shop/hat/buy", follow_redirects=True)
    assert "Не хватает" in poor.text

    # Снятие и попытка надеть некупленное.
    off = registered_client.post("/shop/cap/toggle", follow_redirects=True)
    assert "снят" in off.text.lower()
    assert registered_client.get("/api/shop").json()["equipped"] == {}
    not_owned = registered_client.post("/shop/crown/toggle", follow_redirects=True)
    assert "Сначала купи" in not_owned.text
    unknown = registered_client.post("/shop/unknown/buy", follow_redirects=True)
    assert "нет в магазине" in unknown.text


def test_exports_csv_and_json(registered_client):
    add_expense(registered_client, 199.5, "food", "продукты; акция", "2026-06-01")
    add_expense(registered_client, 80, "cafe", "")
    csv_response = registered_client.get("/export/expenses.csv")
    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.headers["content-type"]
    assert "attachment" in csv_response.headers["content-disposition"]
    text = csv_response.content.decode("utf-8-sig")
    header = text.splitlines()[0]
    assert header == "id;date;category_key;category;amount;note"
    assert "199.50" in text
    assert '"продукты; акция"' in text
    assert "Продукты" in text

    json_response = registered_client.get("/export/expenses.json")
    assert json_response.status_code == 200
    payload = json_response.json()
    assert payload["username"] == "tester"
    assert payload["daily_limit"] == 600
    assert len(payload["expenses"]) == 2
    assert payload["expenses"][0]["category_name"] == "Продукты"


def test_analytics_page_empty_and_with_data(registered_client):
    empty = registered_client.get("/analytics")
    assert empty.status_code == 200
    assert "Прогноз появится" in empty.text
    assert "data:image/png;base64," not in empty.text

    today = date.today()
    add_expense(registered_client, 200, "food", "", (today - timedelta(days=2)).isoformat())
    add_expense(registered_client, 900, "cafe", "", (today - timedelta(days=1)).isoformat())
    add_expense(registered_client, 150, "transport", "", today.isoformat())
    page = registered_client.get("/analytics?period=30")
    assert page.status_code == 200
    assert "Кафе и перекусы" in page.text
    assert "data:image/png;base64," in page.text
    assert "По среднему темпу" in page.text
    assert "линейной регрессии" in page.text
    assert "Курсы ЦБ РФ" in page.text

    week = registered_client.get("/analytics?period=7")
    assert week.status_code == 200
    bad = registered_client.get("/analytics?period=999")
    assert bad.status_code == 200
    assert "30 дней" in bad.text


def test_assets_are_not_cached_stale(client):
    home = client.get("/")
    assert home.headers["cache-control"] == "no-cache"
    assert "/static/css/style.css?v=" in home.text
    assert 'name="color-scheme"' in home.text
    css = client.get("/static/css/style.css")
    assert css.status_code == 200
    assert css.headers["cache-control"] == "no-cache"
    assert ".task-list" in css.text
    js = client.get("/static/js/app.js")
    assert js.status_code == 200
    assert "data-claim-task" in js.text
