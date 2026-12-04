"""History (SC8): every past month, and a month-to-month comparison table."""
from flask import Blueprint, g, render_template

import db
from models.month import Month
from repositories import CategoryRepository, TransactionRepository
from routes.helpers import login_required, month_from_request, today
from services.goal_tracker import GoalTracker
from services.history_service import HistoryService

bp = Blueprint("history", __name__, url_prefix="/history")
COLUMNS = 6


@bp.route("/")
@login_required
def index():
    conn = db.get_db()
    last = month_from_request()                 # newest month shown in the table
    current = Month.from_date(today())
    first = GoalTracker.add_months(last, -(COLUMNS - 1))
    months = [GoalTracker.add_months(first, i) for i in range(COLUMNS)]
    txns = TransactionRepository(conn)
    table = HistoryService().comparison(months, txns.monthly_totals(g.user.id, first, last),
                                        CategoryRepository(conn).list_for_user(g.user.id))
    return render_template("history/index.html", table=table, last=last,
                           months_with_data=txns.months_with_data(g.user.id),
                           earlier=GoalTracker.add_months(last, -COLUMNS).key,
                           later=GoalTracker.add_months(last, COLUMNS).key
                           if last < current else None)
