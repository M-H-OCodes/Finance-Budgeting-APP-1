"""Small helpers shared by the blueprints."""
import functools
from datetime import date, datetime, timedelta, timezone

from flask import abort, current_app, flash, g, redirect, request, url_for

import db
from models.money import Money
from models.month import Month
from repositories import (AlertRepository, BudgetRepository, CategoryRepository,
                          TransactionRepository)
from services.alert_engine import AlertEngine


def login_required(view):
    """Decorator: send visitors to the login page if they are not signed in."""
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.get("user") is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)
    return wrapped


def today() -> date:
    """Today's date in Pakistan, even if the server's clock is on UTC."""
    offset = timezone(timedelta(hours=current_app.config["APP_UTC_OFFSET_HOURS"]))
    return datetime.now(offset).date()


def month_from_request(param: str = "month") -> Month:
    """The ?month=YYYY-MM in the URL, or the current month. Bad input -> 404."""
    key = request.args.get(param)
    if not key:
        return Month.from_date(today())
    try:
        return Month.from_key(key)
    except ValueError:
        abort(404)


def parse_money_field(form, name: str, errors: dict, required: bool = True,
                      label: str = "amount") -> int:
    """Read an amount field into paisa, recording a friendly error if it is
    invalid. Returns 0 when the field is blank and not required."""
    text = (form.get(name) or "").strip()
    if not text and not required:
        return 0
    try:
        return Money.parse(text)
    except ValueError as e:
        errors[name] = str(e) if text else f"Enter the {label}."
        return 0


def parse_date_field(form, name: str, errors: dict) -> date | None:
    """Read an ISO date (what <input type=date> sends) or record an error."""
    try:
        return date.fromisoformat((form.get(name) or "").strip())
    except ValueError:
        errors[name] = "Choose a valid date."
        return None


def refresh_alerts(user_id: int, month: Month) -> list:
    """Re-check the month's alerts after spending or limits change.

    Gathers the data (repositories), lets AlertEngine decide (pure logic),
    saves the new alerts, and shows the loudest one as a toast message.
    """
    conn = db.get_db()
    budget = BudgetRepository(conn).get_for_month(user_id, month)
    spend = TransactionRepository(conn).spend_by_category(user_id, month)
    alert_repo = AlertRepository(conn)
    expenses = CategoryRepository(conn).list_for_user(user_id, "expense")
    names = {c.id: c.name for c in expenses}
    # Fixed costs: the "floor" answer from the Tailor page is their usual amount.
    fixed = {c.id: c.floor_paisa for c in expenses if c.spending_type == "fixed"}
    new_alerts = AlertEngine().check(user_id, month.key, budget.category_limits if budget else {},
                                     spend, alert_repo.fired_keys(user_id, month.key), names, fixed)
    saved = [a for a in new_alerts if alert_repo.insert_if_new(a)]
    visible = [a for a in saved if not a.is_read]
    if visible:
        loudest = max(visible, key=lambda a: a.threshold)
        category = "danger" if loudest.level == "critical" else \
                   "warning" if loudest.level == "warning" else "info"
        flash(f"{loudest.title()}. {loudest.message()}", category)
    return saved
