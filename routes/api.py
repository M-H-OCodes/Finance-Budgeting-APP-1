"""Small JSON endpoints used by JavaScript (instant feedback, offline sync)."""
import re
from datetime import date

from flask import Blueprint, g, jsonify, request

import db
from models.money import Money
from models.month import Month
from models.transaction import Transaction
from repositories import AlertRepository, CategoryRepository, TransactionRepository
from routes.helpers import login_required, refresh_alerts, today
from routes.transactions import budget_impact

UUID_PATTERN = re.compile(r"[0-9a-fA-F-]{36}")
MAX_SYNC_ITEMS = 200

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.route("/budget-impact")
@login_required
def impact():
    """What would this expense do to its category budget?

    The calculation runs here in Python (the source of truth); JavaScript
    only displays the answer while the user types.
    """
    try:
        category_id = int(request.args["category_id"])
        amount = Money.parse(request.args.get("amount", ""))
        txn_date = date.fromisoformat(request.args["date"])
    except (KeyError, ValueError):
        return jsonify({"ok": False}), 400
    editing = None
    if request.args.get("txn_id", "").isdigit():
        editing = TransactionRepository(db.get_db()).get(g.user.id, int(request.args["txn_id"]))
    result = budget_impact(g.user.id, category_id, amount, txn_date, editing)
    if result is None:
        return jsonify({"ok": True, "has_limit": False})
    after = result.percent_after
    return jsonify({
        "ok": True,
        "has_limit": True,
        "percent_after": None if after == float("inf") else round(after, 1),
        "level": result.level,
        "goes_over": result.goes_over or (after is not None and after >= 100),
        "remaining_after": result.remaining_after,
        "remaining_after_text": Money.format(result.remaining_after),
    })


@bp.route("/alerts/pending")
@login_required
def pending_alerts():
    """Unread 75% and 100% alerts, for browser notifications."""
    alerts = AlertRepository(db.get_db()).unread(g.user.id, min_threshold=75)
    return jsonify([{"id": a.id, "title": a.title(), "body": a.message(), "level": a.level}
                    for a in alerts])


@bp.route("/categories")
@login_required
def categories():
    """Category list cached by the browser so the OFFLINE form can show it (E5)."""
    return jsonify([{"id": c.id, "name": c.display_name, "kind": c.kind, "icon": c.icon_char}
                    for c in CategoryRepository(db.get_db()).list_for_user(g.user.id)])


@bp.route("/sync", methods=["POST"])
@login_required
def sync():
    """Receive transactions that were saved in the browser while offline (E5).

    Each item carries a client_uuid made by the browser. The column is
    UNIQUE, so if the same item is sent twice (e.g. the connection dropped
    after saving but before the reply arrived) it is recognised and not
    saved twice: the sync is idempotent. Every item is validated with the
    same rules as the normal form; the server is the source of truth.
    """
    payload = request.get_json(silent=True) or {}
    items = payload.get("items")
    if not isinstance(items, list) or len(items) > MAX_SYNC_ITEMS:
        return jsonify({"ok": False, "error": "Bad request."}), 400
    conn = db.get_db()
    repo = TransactionRepository(conn)
    categories = {c.id: c for c in CategoryRepository(conn).list_for_user(g.user.id)}
    results, months = [], set()
    for item in items:
        if not isinstance(item, dict) or not UUID_PATTERN.fullmatch(str(item.get("client_uuid", ""))):
            results.append({"client_uuid": item.get("client_uuid") if isinstance(item, dict) else None,
                            "ok": False, "errors": ["Missing id."]})
            continue
        uid = item["client_uuid"]
        if repo.client_uuid_exists(uid):
            results.append({"client_uuid": uid, "ok": True, "duplicate": True})
            continue
        errors = {}
        try:
            amount = Money.parse(item.get("amount"))
        except ValueError as e:
            amount, errors["amount"] = 0, str(e)
        try:
            txn_date = date.fromisoformat(str(item.get("txn_date")))
        except ValueError:
            txn_date, errors["txn_date"] = None, "Invalid date."
        category = categories.get(item.get("category_id") if isinstance(item.get("category_id"), int) else -1)
        if category is None or category.kind != item.get("kind"):
            errors["category_id"] = "Unknown category."
        txn = Transaction(g.user.id, category.id if category else None, amount, txn_date,
                          str(item.get("description", ""))[:200], client_uuid=uid)
        for field, message in txn.validate(today()).items():
            errors.setdefault(field, message)
        if errors:
            results.append({"client_uuid": uid, "ok": False, "errors": list(errors.values())})
            continue
        repo.add(txn)
        if category.kind == "expense":
            months.add(Month.from_date(txn_date))
        results.append({"client_uuid": uid, "ok": True})
    for month in months:
        refresh_alerts(g.user.id, month)
    return jsonify({"ok": True, "results": results})
