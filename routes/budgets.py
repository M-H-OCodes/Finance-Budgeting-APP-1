"""Monthly budgets (SC3) and remaining budget (SC4)."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

import db
from models.budget import Budget
from models.month import Month
from repositories import BudgetRepository, CategoryRepository, TransactionRepository
from routes.helpers import login_required, month_from_request, parse_money_field, refresh_alerts, today
from services.budget_calculator import BudgetCalculator

bp = Blueprint("budgets", __name__, url_prefix="/budget")


@bp.route("/")
@login_required
def index():
    conn = db.get_db()
    month = month_from_request()
    budgets = BudgetRepository(conn)
    budget = budgets.get_for_month(g.user.id, month)
    txns = TransactionRepository(conn)
    calculator = BudgetCalculator()
    lines, overall = [], None
    if budget:
        lines = calculator.lines(budget, CategoryRepository(conn).list_for_user(g.user.id),
                                 txns.spend_by_category(g.user.id, month))
        overall = calculator.overall(budget, txns.totals_for_month(g.user.id, month)["expense"])
    return render_template("budgets/index.html", month=month, budget=budget, lines=lines,
                           overall=overall, previous=budgets.latest_before(g.user.id, month),
                           days_left=month.days_left(today()))


@bp.route("/edit", methods=["GET", "POST"])
@login_required
def edit():
    conn = db.get_db()
    month = month_from_request()
    repo = BudgetRepository(conn)
    existing = repo.get_for_month(g.user.id, month)
    expenses = CategoryRepository(conn).list_for_user(g.user.id, "expense")
    errors, over_warning = {}, False

    if request.method == "POST":
        form = request.form
        total = parse_money_field(form, "total_limit", errors, label="total budget")
        target = parse_money_field(form, "savings_target", errors, required=False)
        limits = {}
        for c in expenses:
            if (form.get(f"limit_{c.id}") or "").strip():
                limits[c.id] = parse_money_field(form, f"limit_{c.id}", errors)
        budget = Budget(g.user.id, month, total, target, limits,
                        existing.id if existing else None)
        for field, message in budget.validate().items():
            errors.setdefault(field, message)

        # SC3: warn (not block) when category limits add up to more than
        # the total. The user can still choose "Save anyway".
        if not errors and budget.limits_exceed_total() and form.get("confirm_over") != "1":
            over_warning = True
        elif not errors:
            repo.save(budget)
            refresh_alerts(g.user.id, month)  # lower limits may cross thresholds
            flash(f"Budget for {month.label} saved.", "success")
            if request.args.get("first"):
                return redirect(url_for("goals.edit", first=1))      # onboarding step 4
            return redirect(url_for("budgets.index", month=month.key))
        values = form
    else:
        values = None

    # Suggested starting point for a new budget: income minus savings.
    suggested_total = max(g.user.monthly_income_paisa - g.user.savings_target_paisa, 0)
    return render_template("budgets/edit.html", month=month, budget=existing,
                           expenses=expenses, errors=errors, values=values,
                           over_warning=over_warning, suggested_total=suggested_total,
                           previous=repo.latest_before(g.user.id, month))


@bp.route("/copy", methods=["POST"])
@login_required
def copy_previous():
    """Copy the most recent earlier budget into this month (SC3)."""
    month = month_from_request()
    repo = BudgetRepository(db.get_db())
    previous = repo.latest_before(g.user.id, month)
    if previous is None:
        flash("There is no earlier budget to copy.", "warning")
        return redirect(url_for("budgets.edit", month=month.key))
    repo.save(previous.copy_for(month))
    refresh_alerts(g.user.id, month)
    flash(f"Copied your {previous.month.label} budget. Check it and adjust if needed.",
          "success")
    return redirect(url_for("budgets.edit", month=month.key))
