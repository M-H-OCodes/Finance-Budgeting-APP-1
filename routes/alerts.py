"""Alert centre (SC6): list, acknowledge, mark all read."""
from flask import Blueprint, g, redirect, render_template, request, url_for

import db
from repositories import AlertRepository
from routes.helpers import login_required, month_from_request

bp = Blueprint("alerts", __name__, url_prefix="/alerts")


@bp.route("/")
@login_required
def index():
    month = month_from_request()
    alerts = AlertRepository(db.get_db()).list_for_month(g.user.id, month.key)
    return render_template("alerts/list.html", month=month, alerts=alerts)


def _back():
    """Return to the page the button was on (only local paths are allowed)."""
    target = request.form.get("next", "")
    return redirect(target if target.startswith("/") and not target.startswith("//")
                    else url_for("alerts.index"))


@bp.route("/<int:alert_id>/read", methods=["POST"])
@login_required
def mark_read(alert_id: int):
    AlertRepository(db.get_db()).mark_read(g.user.id, alert_id)
    return _back()


@bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    AlertRepository(db.get_db()).mark_all_read(g.user.id)
    return _back()
