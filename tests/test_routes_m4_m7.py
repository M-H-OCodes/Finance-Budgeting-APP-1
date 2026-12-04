"""End-to-end tests for Milestones 4–7 through Flask."""
import io
import json
import time
import uuid
from datetime import date

import db
from repositories import TransactionRepository
from tests.test_routes import add_txn, ids, register, set_budget

TODAY = date.today()


def login_with_data(client, app):
    register(client)
    uid, cats = ids(app)
    add_txn(client, cats["Stipend"], "40000", kind="income", desc="Stipend")
    add_txn(client, cats["Food"], "1200", desc="Mess bill")
    add_txn(client, cats["Entertainment"], "800", desc="Cinema")
    return uid, cats


# ---------------- fixed costs (client decision) ------------------------------
def test_fixed_gym_cost_only_alerts_when_it_goes_up(client, app):
    register(client)
    _, cats = ids(app)
    tailor = {f"type_{cid}": "flexible" for cid in cats.values()}
    tailor[f"type_{cats['Gym']}"] = "fixed"
    tailor[f"floor_{cats['Gym']}"] = "2500"
    client.post("/categories/tailor", data=tailor)
    add_txn(client, cats["Gym"], "2500", desc="Gym fee")
    assert b"cost went up" not in client.get("/alerts/").data
    r = add_txn(client, cats["Gym"], "300", desc="Gym fee increase")
    assert b"Yes, add it anyway" in r.data                      # warned before saving
    add_txn(client, cats["Gym"], "300", desc="Gym fee increase", confirm=True)
    assert b"Gym cost went up" in client.get("/alerts/").data


# ---------------- M4: dashboard + charts --------------------------------------
def test_dashboard_has_all_sc10_parts(client, app):
    login_with_data(client, app)
    page = client.get("/").get_data(as_text=True)
    for text in ("Spent", "Income", "Budget left", "Predicted savings", "Days left",
                 "Top 3 categories", "Latest alerts", "Rs 1,200"):
        assert text in page


def test_insights_page_has_three_charts_with_tables(client, app):
    _, cats = login_with_data(client, app)
    set_budget(client, "30000", {cats["Food"]: "8000"})
    page = client.get("/insights/").get_data(as_text=True)
    for chart in ('data-chart="doughnut"', 'data-chart="bars"', 'data-chart="burn"'):
        assert chart in page
    assert page.count("Show as table") == 3


# ---------------- M5: forecast, suggestions, goal -----------------------------
def test_forecast_page_compares_both_methods(client, app):
    login_with_data(client, app)
    page = client.get("/forecast/").get_data(as_text=True)
    assert "Linear (average so far)" in page and "Weighted 7-day average" in page


def test_goal_create_validate_and_show_progress(client, app):
    register(client)
    bad = client.post("/goal/edit", data={"name": "", "target": "0"})
    assert b"Name must be 1" in bad.data and b"Goal amount must be more than" in bad.data
    client.post("/goal/edit", data={"name": "Emergency fund", "target": "200,000",
                                    "already_saved": "15,000"})
    page = client.get("/goal/").get_data(as_text=True)
    assert "Rs 15,000" in page and "Rs 185,000" in page and "ASAP" in page


def test_onboarding_goes_through_four_steps(client):
    r = register(client)
    assert "/categories/tailor?first=1" in r.headers["Location"]
    assert "/budget/edit?first=1" in client.post("/categories/tailor?first=1", data={}).headers["Location"]
    r = client.post("/budget/edit?first=1", data={"total_limit": "35000"})
    assert "/goal/edit?first=1" in r.headers["Location"]
    assert b"Step 4 of 4" in client.get("/goal/edit?first=1").data


# ---------------- M6: history + search ---------------------------------------
def test_history_comparison_table(client, app):
    login_with_data(client, app)
    page = client.get("/history/").get_data(as_text=True)
    assert "Total spent" in page and "Rs 2,000" in page and "Saved" in page


def test_search_filters_and_partial_results(client, app):
    login_with_data(client, app)
    r = client.get("/transactions/search?q=CINEMA").get_data(as_text=True)
    assert "Cinema" in r and "Mess bill" not in r
    r = client.get("/transactions/search?min=1000&sort=amount_asc&partial=1").get_data(as_text=True)
    assert "<html" not in r                                   # only the fragment
    assert r.index("Mess bill") < r.index("Stipend")          # Rs 1,200 before Rs 40,000


def test_search_rejects_impossible_ranges(client, app):
    login_with_data(client, app)
    page = client.get("/transactions/search?min=500&max=100&from=2026-12-10&to=2026-12-01").data
    assert b"Maximum must be at least the minimum" in page and b"must be on or after" in page


# ---------------- M7: undo, recurring, export, sync --------------------------
def test_undo_restores_the_last_deleted(client, app):
    login_with_data(client, app)
    client.post("/transactions/3/delete")
    assert b"Undo" in client.get("/transactions/").data
    client.post("/transactions/undo")
    assert b"Cinema" in client.get("/transactions/").data


def test_undo_is_refused_after_the_time_limit(client, app, monkeypatch):
    login_with_data(client, app)
    client.post("/transactions/3/delete")
    real = time.time()
    monkeypatch.setattr(time, "time", lambda: real + 60)
    r = client.post("/transactions/undo", follow_redirects=True)
    assert b"Too late to undo" in r.data and b"Cinema" not in client.get("/transactions/").data


def test_recurring_payment_is_generated_once(client, app):
    register(client)
    uid, cats = ids(app)
    client.post("/recurring/new", data={"description": "Gym membership", "amount": "2500",
                                        "category_id": cats["Gym"], "day_of_month": "1"})
    client.get("/")
    client.get("/")
    with app.app_context():
        found = [t for t in TransactionRepository(db.get_db()).all_for_user(uid)
                 if t.description == "Gym membership"]
    # A rule whose day has already passed this month starts NEXT month (no
    # surprise back-dated entry); on the 1st itself it is due today. Either
    # way, visiting twice never creates it twice.
    assert len(found) == (1 if TODAY.day == 1 else 0)
    assert b"Gym membership" in client.get("/recurring/").data


def test_csv_export(client, app):
    login_with_data(client, app)
    r = client.get("/reports/transactions.csv")
    text = r.data.decode("utf-8-sig")
    assert r.mimetype == "text/csv" and "Cinema" in text and "-800" in text


def test_backup_and_restore_round_trip(client, app):
    login_with_data(client, app)
    backup = client.get("/reports/backup.json").data
    client.post("/transactions/2/delete")
    r = client.post("/reports/restore", data={"confirm": "1",
                    "backup": (io.BytesIO(backup), "backup.json")},
                    content_type="multipart/form-data", follow_redirects=True)
    assert b"Backup restored: 3 transactions" in r.data
    assert b"Mess bill" in client.get("/transactions/").data


def test_bad_backup_changes_nothing(client, app):
    login_with_data(client, app)
    data = json.loads(client.get("/reports/backup.json").data)
    data["transactions"][0]["amount_paisa"] = -1
    r = client.post("/reports/restore", data={"confirm": "1",
                    "backup": (io.BytesIO(json.dumps(data).encode()), "x.json")},
                    content_type="multipart/form-data")
    assert b"Nothing was changed" in r.data
    assert b"Cinema" in client.get("/transactions/").data


def test_monthly_report_page(client, app):
    login_with_data(client, app)
    page = client.get("/reports/monthly").get_data(as_text=True)
    assert "Monthly report" in page and "Cinema" in page and "print.css" in page


def test_offline_sync_is_validated_and_idempotent(client, app):
    uid, cats = login_with_data(client, app)
    item = {"client_uuid": str(uuid.uuid4()), "kind": "expense", "category_id": cats["Food"],
            "amount": "350", "txn_date": TODAY.isoformat(), "description": "Chai (offline)"}
    bad = dict(item, client_uuid=str(uuid.uuid4()), amount="-5")
    first = client.post("/api/sync", json={"items": [item, bad]}).get_json()
    assert [r["ok"] for r in first["results"]] == [True, False]
    again = client.post("/api/sync", json={"items": [item]}).get_json()
    assert again["results"][0]["duplicate"] is True
    with app.app_context():
        chai = [t for t in TransactionRepository(db.get_db()).all_for_user(uid)
                if t.description == "Chai (offline)"]
    assert len(chai) == 1


def test_sync_needs_a_csrf_token(tmp_path):
    from app import create_app
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "s.sqlite3")})
    assert app.test_client().post("/api/sync", json={"items": []}).status_code == 400
