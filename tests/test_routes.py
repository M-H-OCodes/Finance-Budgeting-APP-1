"""End-to-end tests through Flask: pages, security and the main flows."""
from datetime import date

import db
from repositories import AlertRepository, CategoryRepository
from tests.conftest import register


def ids(app, username="ali"):
    """{category name: id} for a user, read straight from the database."""
    with app.app_context():
        conn = db.get_db()
        uid = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]
        return uid, {c.name: c.id for c in CategoryRepository(conn).list_for_user(uid)}


def add_txn(client, cat_id, amount, kind="expense", desc="Item", confirm=False, d=None):
    data = {"kind": kind, f"category_id_{kind}": cat_id, "amount": amount,
            "txn_date": (d or date.today()).isoformat(), "description": desc}
    if confirm:
        data["confirm_over"] = "1"
    return client.post("/transactions/new", data=data)


def set_budget(client, total, limits):
    data = {"total_limit": total, "savings_target": "5000"}
    data.update({f"limit_{cid}": value for cid, value in limits.items()})
    return client.post("/budget/edit", data=data)


# ---------------- accounts and security (E1) ---------------------------------
def test_pages_need_login(client):
    for path in ("/", "/transactions/", "/budget/", "/categories/", "/alerts/", "/account"):
        response = client.get(path)
        assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_register_validates_and_logs_in(client):
    bad = register(client, password="short")
    assert b"Use at least 8 characters" in bad.data
    good = register(client)
    assert good.status_code == 302 and "/categories/tailor" in good.headers["Location"]
    assert client.get("/").status_code == 200


def test_duplicate_username_rejected(client):
    register(client)
    client.post("/logout")
    assert b"That username is taken" in register(client, username="ALI").data


def test_login_gives_the_same_message_for_any_failure(client):
    register(client)
    client.post("/logout")
    wrong_pw = client.post("/login", data={"username": "ali", "password": "nope12345"})
    no_user = client.post("/login", data={"username": "ghost", "password": "nope12345"})
    assert b"Username or password is incorrect" in wrong_pw.data
    assert b"Username or password is incorrect" in no_user.data


def test_login_ignores_offsite_next_links(client):
    register(client)
    client.post("/logout")
    r = client.post("/login?next=https://evil.example", data={"username": "ali", "password": "abc12345"})
    assert r.headers["Location"] == "/"


def test_csrf_blocks_forged_forms(tmp_path):
    from app import create_app
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "csrf.sqlite3")})
    response = app.test_client().post("/register", data={"username": "x"})
    assert response.status_code == 400 and b"This form has expired" in response.data


def test_finance_pages_are_never_cached(client):
    register(client)
    assert client.get("/").headers["Cache-Control"] == "no-store"


# ---------------- transactions (SC1) -----------------------------------------
def test_add_income_and_expense(client, app):
    register(client)
    _, cats = ids(app)
    assert add_txn(client, cats["Stipend"], "40,000", kind="income", desc="December stipend").status_code == 302
    assert add_txn(client, cats["Food"], "450", desc="Biryani").status_code == 302
    page = client.get("/transactions/").data
    assert b"Biryani" in page and b"Rs 40,000" in page


def test_invalid_transaction_shows_friendly_errors(client, app):
    register(client)
    _, cats = ids(app)
    r = add_txn(client, cats["Food"], "12.345", desc="", d=date(2099, 1, 1))
    assert b"Use at most 2 decimal places" in r.data
    assert b"Description must be 1" in r.data
    assert b"Date cannot be more than 1 day in the future" in r.data


def test_expense_cannot_use_an_income_category(client, app):
    register(client)
    _, cats = ids(app)
    r = add_txn(client, cats["Stipend"], "100")      # kind=expense with an income id
    assert b"Choose one of your categories" in r.data


def test_cannot_open_another_users_transaction(client, app):
    register(client)
    _, cats = ids(app)
    add_txn(client, cats["Food"], "100")
    client.post("/logout")
    register(client, username="bilal")
    assert client.get("/transactions/1/edit").status_code == 404
    assert client.post("/transactions/1/delete").status_code == 404


def test_edit_and_delete_with_confirmation(client, app):
    register(client)
    _, cats = ids(app)
    add_txn(client, cats["Food"], "100", desc="Tea")
    assert b"Delete this transaction?" in client.get("/transactions/1/delete").data
    client.post("/transactions/1/edit", data={"kind": "expense", "category_id_expense": cats["Food"],
                                              "amount": "150", "txn_date": date.today().isoformat(),
                                              "description": "Tea and biscuits"})
    assert b"Tea and biscuits" in client.get("/transactions/").data
    client.post("/transactions/1/delete", follow_redirects=True)   # shows the "Deleted" toast
    assert b"Tea and biscuits" not in client.get("/transactions/").data


# ---------------- categories (SC2) -------------------------------------------
def test_custom_category_and_duplicate_check(client):
    register(client)
    data = {"kind": "expense", "name": "Books", "colour": "#4F46E5", "icon": "book",
            "spending_type": "essential", "floor": "1000"}
    assert client.post("/categories/new", data=data).status_code == 302
    data["name"] = "  BOOKS "
    assert "You already have a category called".encode() in client.post("/categories/new", data=data).data


def test_custom_income_goes_under_other_income(client):
    register(client)
    client.post("/categories/new", data={"kind": "income", "name": "Tutoring",
                                         "colour": "#0E7490", "icon": "teach"})
    assert "Other income › Tutoring".encode() in client.get("/categories/").data


def test_deleting_a_used_category_asks_where_to_move(client, app):
    register(client)
    _, cats = ids(app)
    add_txn(client, cats["Miscellaneous"], "300", desc="Stationery")
    page = client.get(f"/categories/{cats['Miscellaneous']}/delete").data
    assert b"Where should it go?" in page
    assert b"Choose where to move" in client.post(f"/categories/{cats['Miscellaneous']}/delete").data
    client.post(f"/categories/{cats['Miscellaneous']}/delete", data={"move_to": cats["Education"]})
    _, after = ids(app)
    assert "Miscellaneous" not in after
    assert b"Education" in client.get("/transactions/").data


def test_tailor_questionnaire_saves_answers(client, app):
    register(client)
    _, cats = ids(app)
    data = {f"type_{cid}": "flexible" for cid in cats.values()}
    data[f"type_{cats['Gym']}"] = "fixed"
    data[f"floor_{cats['Food']}"] = "6000"
    client.post("/categories/tailor", data=data)
    uid, _ = ids(app)
    with app.app_context():
        food = CategoryRepository(db.get_db()).get(uid, cats["Food"])
        gym = CategoryRepository(db.get_db()).get(uid, cats["Gym"])
    assert food.floor_paisa == 600_000 and gym.spending_type == "fixed" and not gym.is_cuttable


# ---------------- budgets + alerts (SC3, SC4, SC6) ---------------------------
def test_budget_warns_when_limits_exceed_total(client, app):
    register(client)
    _, cats = ids(app)
    r = set_budget(client, "10000", {cats["Food"]: "8000", cats["Gym"]: "5000"})
    assert b"add up to more than your total" in r.data and b"Save anyway" in r.data
    data = {"total_limit": "10000", "confirm_over": "1",
            f"limit_{cats['Food']}": "8000", f"limit_{cats['Gym']}": "5000"}
    assert client.post("/budget/edit", data=data).status_code == 302


def test_remaining_budget_updates_after_each_change(client, app):
    register(client)
    _, cats = ids(app)
    set_budget(client, "30000", {cats["Food"]: "8000"})
    add_txn(client, cats["Food"], "2000")
    assert b"Rs 6,000 left" in client.get("/budget/").data
    add_txn(client, cats["Food"], "1000")
    assert b"Rs 5,000 left" in client.get("/budget/").data
    client.post("/transactions/2/delete")
    assert b"Rs 6,000 left" in client.get("/budget/").data


def test_alerts_escalate_and_never_repeat(client, app):
    register(client)
    uid, cats = ids(app)
    set_budget(client, "30000", {cats["Food"]: "8000"})
    add_txn(client, cats["Food"], "2000")           # 25%
    add_txn(client, cats["Food"], "100")            # 26%: no new alert
    add_txn(client, cats["Food"], "4000")           # 76%: 50 (silent) + 75
    with app.app_context():
        alerts = AlertRepository(db.get_db()).list_for_month(uid, date.today().strftime("%Y-%m"))
    assert sorted(a.threshold for a in alerts) == [25, 50, 75]
    assert b"is at 75%" in client.get("/").data      # amber banner on the dashboard


def test_going_over_budget_needs_confirmation(client, app):
    register(client)
    _, cats = ids(app)
    set_budget(client, "30000", {cats["Entertainment"]: "1000"})
    first = add_txn(client, cats["Entertainment"], "1500", desc="Cinema")
    assert first.status_code == 200 and b"Yes, add it anyway" in first.data
    assert b"Cinema" not in client.get("/transactions/").data          # not saved yet
    second = add_txn(client, cats["Entertainment"], "1500", desc="Cinema", confirm=True)
    assert second.status_code == 302
    page = client.get("/budget/").data
    assert b"Entertainment budget used up" in page                     # red banner everywhere


def test_copy_last_months_budget(client, app):
    register(client)
    _, cats = ids(app)
    this_month = date.today().replace(day=1)
    last_month = date(this_month.year - (this_month.month == 1),
                      12 if this_month.month == 1 else this_month.month - 1, 1)
    client.post(f"/budget/edit?month={last_month:%Y-%m}",
                data={"total_limit": "33000", f"limit_{cats['Food']}": "9000"})
    client.post("/budget/copy")
    assert b'value="33000"' in client.get("/budget/edit").data


def test_budget_impact_api(client, app):
    register(client)
    _, cats = ids(app)
    set_budget(client, "30000", {cats["Food"]: "1000"})
    r = client.get(f"/api/budget-impact?category_id={cats['Food']}&amount=900"
                   f"&date={date.today().isoformat()}").get_json()
    assert r["has_limit"] and r["level"] == "warning" and r["remaining_after_text"] == "Rs 100"


# ---------------- PWA ---------------------------------------------------------
def test_pwa_files_are_served(client):
    sw = client.get("/sw.js")
    assert sw.status_code == 200 and sw.mimetype == "application/javascript"
    manifest = client.get("/manifest.webmanifest").get_json(force=True)
    sizes = {icon["sizes"] for icon in manifest["icons"]}
    assert {"192x192", "512x512"} <= sizes and manifest["display"] == "standalone"
    assert client.get("/offline").status_code == 200
    assert client.get("/install").status_code == 200
