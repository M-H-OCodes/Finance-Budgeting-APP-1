"""Charts page (SC5): doughnut, budget vs actual, burn rate. Any month."""
from flask import Blueprint, g, render_template

import db
from models.month import Month
from repositories import BudgetRepository, CategoryRepository, TransactionRepository
from routes.helpers import login_required, month_from_request, today
from services.budget_calculator import BudgetCalculator
from services.spending_analysis import SpendingAnalyzer

bp = Blueprint("analysis", __name__, url_prefix="/insights")


@bp.route("/")
@login_required
def index():
    conn = db.get_db()
    month = month_from_request()
    now = today()
    current = Month.from_date(now)
    txns = TransactionRepository(conn)
    categories = CategoryRepository(conn).list_for_user(g.user.id)
    spend = txns.spend_by_category(g.user.id, month)
    budget = BudgetRepository(conn).get_for_month(g.user.id, month)

    analyzer = SpendingAnalyzer()
    slices = analyzer.breakdown(categories, spend)
    lines = BudgetCalculator().lines(budget, categories, spend) if budget else []
    # Past months: show every day. This month: only up to today.
    up_to = now.day if month == current else (month.days if month < current else 0)
    burn = analyzer.burn_chart(txns.daily_totals(g.user.id, month), month.days, up_to,
                               budget.total_limit_paisa if budget else None)
    return render_template("analysis/index.html", month=month, slices=slices,
                           bars=analyzer.budget_vs_actual(lines), burn=burn, budget=budget,
                           total=sum(spend.values()), has_next=month < current)
