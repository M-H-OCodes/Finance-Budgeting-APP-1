"""Recurring payments (E2): e.g. gym fee on the 5th of every month."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

import db
from models.month import Month
from models.recurring_rule import RecurringRule
from repositories import CategoryRepository, RecurringRuleRepository
from routes.context import run_recurring
from routes.helpers import login_required, parse_money_field, refresh_alerts, today

bp = Blueprint("recurring", __name__, url_prefix="/recurring")


@bp.route("/")
@login_required
def index():
    rules = RecurringRuleRepository(db.get_db()).list_for_user(g.user.id)
    return render_template("recurring/list.html", rules=rules)


def _form(existing: RecurringRule | None):
    repo = RecurringRuleRepository(db.get_db())
    categories = CategoryRepository(db.get_db()).list_for_user(g.user.id)
    form, errors = request.form, {}
    if request.method == "POST":
        amount = parse_money_field(form, "amount", errors)
        try:
            category_id = int(form.get("category_id", ""))
        except ValueError:
            category_id = None
        if category_id not in {c.id for c in categories}:
            category_id = None
        try:
            day = int(form.get("day_of_month", ""))
        except ValueError:
            day = 0
        start = existing.start_month if existing else Month.from_date(today())
        rule = RecurringRule(g.user.id, category_id, amount, form.get("description", ""), day,
                             start, None, existing.last_generated_month if existing else None,
                             ("is_active" in form) if existing else True,   # unticked box sends nothing
                             existing.id if existing else None)
        for field, message in rule.validate().items():
            errors.setdefault(field, message)
        if not errors:
            if existing:
                repo.update(rule)
                flash("Recurring payment updated.", "success")
            else:
                # If today is already past the day, start next month (no surprise back-dated entry).
                if rule.date_in(start) < today():
                    rule = RecurringRule(g.user.id, category_id, amount, rule.description, day,
                                         start, None, start)
                repo.add(rule)
                flash("Recurring payment added. Kifaro will record it automatically.", "success")
            if run_recurring(g.user.id, today()):
                refresh_alerts(g.user.id, Month.from_date(today()))
            return redirect(url_for("recurring.index"))
    return render_template("recurring/form.html", rule=existing, form=form, errors=errors,
                           categories=categories)


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    return _form(None)


@bp.route("/<int:rule_id>/edit", methods=["GET", "POST"])
@login_required
def edit(rule_id: int):
    rule = RecurringRuleRepository(db.get_db()).get(g.user.id, rule_id)
    if rule is None:
        abort(404)
    return _form(rule)


@bp.route("/<int:rule_id>/delete", methods=["POST"])
@login_required
def delete(rule_id: int):
    repo = RecurringRuleRepository(db.get_db())
    if repo.get(g.user.id, rule_id) is None:
        abort(404)
    repo.delete(g.user.id, rule_id)
    flash("Recurring payment removed. Past payments are kept.", "success")
    return redirect(url_for("recurring.index"))
