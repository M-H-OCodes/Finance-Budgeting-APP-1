"""Home screen (SC10): this month at a glance."""
from flask import Blueprint, g, render_template

import db
from models.month import Month
from repositories import (AlertRepository, CategoryRepository, GoalRepository,
                          TransactionRepository)
from routes.context import forecast_bundle, goal_progress
from routes.helpers import login_required, today
from services.budget_calculator import BudgetCalculator
from services.history_service import HistoryService
from services.spending_analysis import SpendingAnalyzer

bp = Blueprint("dashboard", __name__)


@bp.route("/")
@login_required
def index():
    conn = db.get_db()
    now = today()
    month = Month.from_date(now)
    txns = TransactionRepository(conn)
    categories = CategoryRepository(conn).list_for_user(g.user.id)
    spend = txns.spend_by_category(g.user.id, month)
    totals = txns.totals_for_month(g.user.id, month)

    bundle = forecast_bundle(g.user, now)
    budget = bundle["budget"]
    calculator = BudgetCalculator()
    lines, overall = [], None
    if budget:
        lines = calculator.lines(budget, categories, spend)
        overall = calculator.overall(budget, totals["expense"])

    analyzer = SpendingAnalyzer()
    slices = analyzer.breakdown(categories, spend)
    burn = analyzer.burn_chart(txns.daily_totals(g.user.id, month), month.days, now.day,
                               budget.total_limit_paisa if budget else None)

    # E7: compare with the SAME days of last month (1st..today), to be fair.
    previous = month.previous()
    same_day = min(now.day, previous.days)
    prev_spend = txns.spend_by_category_between(
        g.user.id, previous.first_day, previous.first_day.replace(day=same_day))
    insights = HistoryService().insights(spend, prev_spend,
                                         {c.id: c.name for c in categories if c.kind == "expense"})

    goal = GoalRepository(conn).active(g.user.id)
    progress = goal_progress(g.user, goal, now, bundle["chosen"].predicted_savings) if goal else None

    alerts = AlertRepository(conn)
    warnings = [a for a in alerts.unread(g.user.id, min_threshold=75) if a.threshold < 100]
    latest = alerts.highest_per_category(g.user.id, month.key, 3)

    return render_template("dashboard.html", month=month, totals=totals, budget=budget,
                           overall=overall, lines=lines[:5], days_left=month.days_left(now),
                           recent=txns.recent(g.user.id, 5), warnings=warnings,
                           forecast=bundle["chosen"], target=bundle["target"],
                           plan=bundle["plan"], top=analyzer.top(slices, 3), burn=burn,
                           insights=insights, goal=goal, progress=progress,
                           latest_alerts=latest)
