"""Add, list, edit, delete, undo and search transactions (SC1, SC9, E3)."""
import time
from datetime import date
from itertools import groupby

from flask import (Blueprint, abort, flash, g, redirect, render_template, request, session,
                   url_for)

import db
from models.month import Month
from models.transaction import Transaction
from repositories import BudgetRepository, CategoryRepository, TransactionRepository
from routes.helpers import (login_required, month_from_request, parse_date_field,
                            parse_money_field, refresh_alerts, today)
from services.alert_engine import AlertEngine, ImpactPreview
from services.search_service import SORT_KEYS, SearchCriteria, SearchService
from services.undo_stack import UndoStack

UNDO_SECONDS = 10          # the toast shows for 10 s
UNDO_GRACE = 5             # extra seconds for slow connections

bp = Blueprint("transactions", __name__, url_prefix="/transactions")


def budget_impact(user_id: int, category_id: int, amount_paisa: int, txn_date,
                  editing: Transaction | None = None) -> ImpactPreview | None:
    """Gather the numbers for AlertEngine.preview(). None if the category has
    no limit in that month (so there is nothing to warn about)."""
    conn = db.get_db()
    month = Month.from_date(txn_date)
    budget = BudgetRepository(conn).get_for_month(user_id, month)
    limit = budget.limit_for(category_id) if budget else None
    category = CategoryRepository(conn).get(user_id, category_id)
    fixed = category is not None and category.spending_type == "fixed"
    if limit is None and fixed and category.floor_paisa > 0:
        limit = category.floor_paisa          # usual amount of a fixed cost
    if limit is None:
        return None
    spent = TransactionRepository(conn).spend_by_category(user_id, month).get(category_id, 0)
    # When editing, the old amount is already inside `spent`; take it out
    # so the preview is not counting the same transaction twice.
    if editing and editing.category_id == category_id and editing.month_key() == month.key:
        spent -= editing.amount_paisa
    return AlertEngine().preview(spent, limit, amount_paisa, fixed)


@bp.route("/")
@login_required
def index():
    month = month_from_request()
    repo = TransactionRepository(db.get_db())
    txns = repo.list_for_month(g.user.id, month)
    # Group by date for the "day headers" in the list (already sorted by date).
    days = [(day, list(items)) for day, items in groupby(txns, key=lambda t: t.txn_date)]
    current = Month.from_date(today())
    return render_template("transactions/list.html", month=month, days=days,
                           totals=repo.totals_for_month(g.user.id, month),
                           has_next=month < current)


def _form(txn: Transaction | None):
    """Shared add/edit handler. txn is None when adding."""
    conn = db.get_db()
    categories = CategoryRepository(conn).list_for_user(g.user.id)
    form, errors, impact = request.form, {}, None
    default_kind = request.args.get("kind", "expense")

    if request.method == "POST":
        kind = form.get("kind", "expense")
        if kind not in ("expense", "income"):
            kind = "expense"
        amount = parse_money_field(form, "amount", errors)
        txn_date = parse_date_field(form, "txn_date", errors)
        try:
            category_id = int(form.get(f"category_id_{kind}", ""))
        except ValueError:
            category_id = None

        new = Transaction(g.user.id, category_id, amount, txn_date,
                          form.get("description", ""), id=txn.id if txn else None)
        for field, message in new.validate(today()).items():
            errors.setdefault(field, message)

        # SC1 rule "category must exist": it must exist AND belong to this
        # user AND match the chosen kind (no expense filed under Stipend).
        category = CategoryRepository(conn).get(g.user.id, category_id) if category_id else None
        if category_id and (category is None or category.kind != kind):
            errors["category_id"] = "Choose one of your categories."

        if not errors and kind == "expense":
            impact = budget_impact(g.user.id, category_id, amount, txn_date, txn)
            # Going over budget needs an explicit "yes" (louder from 75%+).
            if impact and impact.goes_over and form.get("confirm_over") != "1":
                return render_template("transactions/form.html", txn=txn, form=form,
                                       errors={}, categories=categories, kind=kind,
                                       impact=impact, confirm_needed=True,
                                       category=category, today=today())

        if not errors:
            repo = TransactionRepository(conn)
            if txn:
                repo.update(new)
                flash("Transaction updated.", "success")
            else:
                repo.add(new)
                flash("Transaction added.", "success")
            if kind == "expense":
                refresh_alerts(g.user.id, Month.from_date(txn_date))
            return redirect(url_for("transactions.index",
                                    month=Month.from_date(txn_date).key))
        default_kind = kind

    return render_template("transactions/form.html", txn=txn, form=form, errors=errors,
                           categories=categories, kind=default_kind, impact=impact,
                           confirm_needed=False, category=None, today=today())


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    return _form(None)


@bp.route("/<int:txn_id>/edit", methods=["GET", "POST"])
@login_required
def edit(txn_id: int):
    txn = TransactionRepository(db.get_db()).get(g.user.id, txn_id)
    if txn is None:
        abort(404)
    return _form(txn)


@bp.route("/<int:txn_id>/delete", methods=["GET", "POST"])
@login_required
def delete(txn_id: int):
    """GET shows a confirmation page; only the POST from it deletes (SC1)."""
    repo = TransactionRepository(db.get_db())
    txn = repo.get(g.user.id, txn_id)
    if txn is None:
        abort(404)
    if request.method == "POST":
        repo.delete(g.user.id, txn_id)
        # E3: remember the deleted transaction on the undo stack (kept in
        # the session, so it belongs to this user and this browser only).
        stack = UndoStack(session.get("undo", []))
        stack.push({"id": txn.id, "category_id": txn.category_id, "amount": txn.amount_paisa,
                    "date": txn.txn_date.isoformat(), "description": txn.description,
                    "rule": txn.recurring_rule_id, "created_at": txn.created_at,
                    "deleted_at": time.time()})
        session["undo"] = stack.to_list()
        session["undo_toast"] = txn.description
        return redirect(url_for("transactions.index", month=txn.month_key()))
    return render_template("transactions/delete.html", txn=txn)


@bp.route("/undo", methods=["POST"])
@login_required
def undo():
    """Restore the most recently deleted transaction (top of the stack)."""
    stack = UndoStack(session.get("undo", []))
    if stack.is_empty():
        flash("There is nothing to undo.", "info")
        return redirect(url_for("transactions.index"))
    item = stack.pop()
    session["undo"] = stack.to_list()
    if time.time() - item["deleted_at"] > UNDO_SECONDS + UNDO_GRACE:
        flash("Too late to undo. You can add the transaction again.", "warning")
        return redirect(url_for("transactions.index"))
    txn = Transaction(g.user.id, item["category_id"], item["amount"],
                      date.fromisoformat(item["date"]), item["description"], id=item["id"],
                      recurring_rule_id=item["rule"], created_at=item["created_at"])
    TransactionRepository(db.get_db()).restore(txn)
    refresh_alerts(g.user.id, Month.from_date(txn.txn_date))
    flash(f"Restored “{txn.description}”.", "success")
    return redirect(url_for("transactions.index", month=txn.month_key()))


def _criteria_from(args, errors: dict) -> SearchCriteria:
    """Read the search form (GET parameters) into a SearchCriteria."""
    c = SearchCriteria(keyword=(args.get("q") or "").strip()[:100])
    c.category_ids = {int(x) for x in args.getlist("category") if x.isdigit()}
    for name in ("from", "to"):
        value = (args.get(name) or "").strip()
        if value:
            try:
                setattr(c, f"date_{name}", date.fromisoformat(value))
            except ValueError:
                errors[name] = "Choose a valid date."
    for name, attr in (("min", "min_paisa"), ("max", "max_paisa")):
        if (args.get(name) or "").strip():
            setattr(c, attr, parse_money_field(args, name, errors, label="amount"))
    if c.date_from and c.date_to and c.date_from > c.date_to:
        errors["to"] = "“To” must be on or after “From”."
    if c.min_paisa is not None and c.max_paisa is not None and c.min_paisa > c.max_paisa:
        errors["max"] = "Maximum must be at least the minimum."
    sort = args.get("sort", "date_desc")
    key, _, direction = sort.partition("_")
    c.sort_key = key if key in SORT_KEYS else "date"
    c.descending = direction != "asc"
    return c


@bp.route("/search")
@login_required
def search():
    """Combinable filters + merge sort (SC9). ?partial=1 returns only the
    results list, which search.js swaps in while the user types."""
    errors = {}
    criteria = _criteria_from(request.args, errors)
    results = []
    if not errors:
        everything = TransactionRepository(db.get_db()).all_for_user(g.user.id)
        results = SearchService().search(everything, criteria)
    total_in, total_out = SearchService.totals(results)
    template = "transactions/_results.html" if request.args.get("partial") else "transactions/search.html"
    return render_template(template, results=results, errors=errors, args=request.args,
                           categories=CategoryRepository(db.get_db()).list_for_user(g.user.id),
                           selected=criteria.category_ids, total_in=total_in, total_out=total_out)
