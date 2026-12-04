"""Kifaro: a budgeting app for students. Flask application factory.

Run locally with:  flask --app app run --debug
"""
import logging

from flask import Flask, g, render_template, request, session
from flask_wtf.csrf import CSRFError, CSRFProtect

import db
from config import Config
from models.category import ICONS
from models.money import Money
from repositories import AlertRepository

csrf = CSRFProtect()


def create_app(overrides: dict | None = None) -> Flask:
    """Build and configure the app. Tests pass `overrides` (e.g. a temp DB)."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)

    if app.config["SECRET_KEY"].startswith("dev-only") and not (app.debug or app.testing):
        logging.warning("SECRET_KEY is the development default. Set a real one in production.")

    # CSRF protection: every POST form must carry a secret token that only
    # pages from this site know, so another website cannot submit forms
    # (e.g. "delete all transactions") using the user's logged-in session.
    csrf.init_app(app)
    db.init_app(app)

    from routes.alerts import bp as alerts_bp
    from routes.analysis import bp as analysis_bp
    from routes.api import bp as api_bp
    from routes.auth import bp as auth_bp
    from routes.budgets import bp as budgets_bp
    from routes.categories import bp as categories_bp
    from routes.dashboard import bp as dashboard_bp
    from routes.forecast import bp as forecast_bp
    from routes.goals import bp as goals_bp
    from routes.history import bp as history_bp
    from routes.pwa import bp as pwa_bp
    from routes.recurring import bp as recurring_bp
    from routes.reports import bp as reports_bp
    from routes.transactions import bp as transactions_bp

    for blueprint in (auth_bp, dashboard_bp, transactions_bp, categories_bp, budgets_bp,
                      alerts_bp, analysis_bp, forecast_bp, goals_bp, history_bp,
                      recurring_bp, reports_bp, api_bp, pwa_bp):
        app.register_blueprint(blueprint)

    _register_template_helpers(app)
    _register_error_pages(app)
    return app


def _register_template_helpers(app: Flask) -> None:
    """Filters and values every template can use."""

    @app.template_filter("rs")
    def format_rs(paisa):
        return Money.format(paisa)

    @app.template_filter("money_input")
    def money_input(paisa):
        return Money.to_input(paisa)

    @app.template_filter("dmy")
    def format_dmy(d):
        """Dates are DD/MM/YYYY on screen (ISO is only for storage)."""
        return d.strftime("%d/%m/%Y") if d else ""

    @app.template_filter("pct")
    def format_pct(value):
        if value is None:
            return "–"
        if value == float("inf"):
            return "Over"
        return f"{value:.0f}%"

    @app.context_processor
    def inject_globals():
        user = g.get("user")
        unread = 0
        critical = []
        if user is not None:
            alerts = AlertRepository(db.get_db())
            unread = alerts.unread_count(user.id)
            critical = alerts.unread(user.id, min_threshold=100)
        # E3: show the "Undo" toast once, on the page right after a delete.
        undo_toast = session.pop("undo_toast", None) if user is not None else None
        return {"current_user": user, "unread_alert_count": unread,
                "critical_alerts": critical, "icons": ICONS, "undo_toast": undo_toast,
                "asset_version": app.config["ASSET_VERSION"]}


def _register_error_pages(app: Flask) -> None:
    """Friendly error pages instead of raw server errors."""

    @app.errorhandler(CSRFError)
    def csrf_error(_e):
        return render_template("error.html", code=400, title="This form has expired",
                               message="For your security the form timed out. "
                                       "Go back, refresh the page and try again."), 400

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, title="Page not found",
                               message="That page doesn't exist, or it isn't yours."), 404

    @app.errorhandler(500)
    def server_error(_e):
        return render_template("error.html", code=500, title="Something went wrong",
                               message="Your data is safe. Please try again in a moment."), 500

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        # Pages with someone's finances must not be stored by the browser
        # cache or the service worker. Static files are cached instead.
        if request.endpoint and not request.path.startswith("/static/") \
                and response.mimetype == "text/html":
            response.headers.setdefault("Cache-Control", "no-store")
        return response


if __name__ == "__main__":
    create_app().run(debug=True)
