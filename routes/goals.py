"""Savings goal (SC12)."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

import db
from models.savings_goal import SavingsGoal
from repositories import GoalRepository
from routes.context import forecast_bundle, goal_progress
from routes.helpers import login_required, parse_date_field, parse_money_field, today

bp = Blueprint("goals", __name__, url_prefix="/goal")


@bp.route("/")
@login_required
def index():
    now = today()
    goal = GoalRepository(db.get_db()).active(g.user.id)
    if goal is None:
        return render_template("goals/index.html", goal=None)
    bundle = forecast_bundle(g.user, now)
    progress = goal_progress(g.user, goal, now, bundle["chosen"].predicted_savings)
    if progress.achieved and goal.status == "active":
        flash(f"🎉 You reached your goal “{goal.name}”!", "success")
    return render_template("goals/index.html", goal=goal, progress=progress,
                           forecast=bundle["chosen"], plan=bundle["plan"])


@bp.route("/edit", methods=["GET", "POST"])
@login_required
def edit():
    """Create the goal, or edit the active one."""
    repo = GoalRepository(db.get_db())
    existing = repo.active(g.user.id)
    form, errors = request.form, {}
    if request.method == "POST":
        target = parse_money_field(form, "target", errors, label="goal amount")
        saved = parse_money_field(form, "already_saved", errors, required=False)
        target_date = None
        if (form.get("target_date") or "").strip():
            target_date = parse_date_field(form, "target_date", errors)
        goal = SavingsGoal(g.user.id, form.get("name", ""), target,
                           existing.start_date if existing else today(), target_date, saved,
                           "active", existing.id if existing else None)
        for field, message in goal.validate(today()).items():
            errors.setdefault(field, message)
        if not errors:
            if existing:
                repo.update(goal)
            else:
                repo.add(goal)
            flash("Goal saved.", "success")
            if request.args.get("first"):
                flash("You're all set! Add your stipend as income to get started.", "info")
                return redirect(url_for("dashboard.index"))
            return redirect(url_for("goals.index"))
    return render_template("goals/form.html", goal=existing, form=form, errors=errors,
                           first=request.args.get("first"))
