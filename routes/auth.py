"""Register, log in, log out and account settings (E1).

Ethics: a person's spending reveals a lot about their life. Accounts make
sure each user sees ONLY their own data: every query in the repositories
filters by the logged-in user's id.
"""
from urllib.parse import urlparse

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

import db
from models.user import THEMES, User
from repositories import CategoryRepository, UserRepository
from models.month import Month
from routes.context import run_recurring
from routes.helpers import login_required, parse_money_field, refresh_alerts, today

bp = Blueprint("auth", __name__)


@bp.before_app_request
def load_logged_in_user():
    """Before every request, look up the user whose id is in the session."""
    user_id = session.get("user_id")
    g.user = UserRepository(db.get_db()).get(user_id) if user_id else None
    # E2: once a day, create any recurring payments that have fallen due.
    if g.user and request.endpoint and not request.endpoint.startswith(("static", "pwa", "api")):
        now = today()
        if session.get("recurring_checked") != now.isoformat():
            session["recurring_checked"] = now.isoformat()
            if run_recurring(g.user.id, now):
                refresh_alerts(g.user.id, Month.from_date(now))


def _safe_next(target: str | None) -> str:
    """Only follow ?next= links that stay on this site (stops a fake login
    link from bouncing the user to a phishing page)."""
    if target and target.startswith("/") and not urlparse(target).netloc \
            and not target.startswith("//"):
        return target
    return url_for("dashboard.index")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("dashboard.index"))
    form, errors = request.form, {}
    if request.method == "POST":
        income = parse_money_field(form, "monthly_income", errors, label="monthly stipend")
        target = parse_money_field(form, "savings_target", errors, required=False)
        user = User(form.get("username", ""), monthly_income_paisa=income,
                    savings_target_paisa=target)
        for field, message in user.validate().items():
            errors.setdefault(field, message)

        password = form.get("password", "")
        problem = User.password_problem(password)
        if problem:
            errors["password"] = problem
        elif password != form.get("confirm", ""):
            errors["confirm"] = "Passwords don't match."

        repo = UserRepository(db.get_db())
        if "username" not in errors and repo.username_taken(user.username):
            errors["username"] = "That username is taken. Try another."

        if not errors:
            user.set_password(password)
            user_id = repo.add(user)
            CategoryRepository(db.get_db()).seed_defaults(user_id)
            session.clear()
            session["user_id"] = user_id
            session.permanent = True
            flash("Welcome to Kifaro! First, tell us about your spending.", "success")
            return redirect(url_for("categories.tailor", first=1))
    return render_template("auth/register.html", form=form, errors=errors)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard.index"))
    error = None
    if request.method == "POST":
        user = UserRepository(db.get_db()).get_by_username(request.form.get("username", ""))
        if user and user.check_password(request.form.get("password", "")):
            # Clearing the session first stops "session fixation" attacks.
            session.clear()
            session["user_id"] = user.id
            session.permanent = True
            return redirect(_safe_next(request.args.get("next")))
        # The same message for "no such user" and "wrong password", so the
        # form cannot be used to find out which usernames exist.
        error = "Username or password is incorrect."
    return render_template("auth/login.html", error=error,
                           username=request.form.get("username", ""))


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/account", methods=["GET", "POST"])
@login_required
def account():
    """Change the monthly stipend/income, savings target and theme."""
    errors = {}
    if request.method == "POST":
        form = request.form
        income = parse_money_field(form, "monthly_income", errors, label="monthly stipend")
        target = parse_money_field(form, "savings_target", errors, required=False)
        updated = User(g.user.username, g.user.password_hash, income, target,
                       form.get("theme", "system"), g.user.id, g.user.created_at)
        for field, message in updated.validate().items():
            errors.setdefault(field, message)
        if not errors:
            UserRepository(db.get_db()).update_settings(updated)
            flash("Settings saved.", "success")
            return redirect(url_for("auth.account"))
    return render_template("auth/account.html", errors=errors, themes=THEMES,
                           form=request.form if errors else None)
