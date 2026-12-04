"""Gathers database data and hands it to the pure services.

Routes call these helpers so the same forecast is shown on the dashboard,
the forecast page and the goal page. Only repositories and services are
used here: no SQL and no maths of its own.
"""
from datetime import date

from flask import flash

import db
from models.month import Month
from repositories import (BudgetRepository, CategoryRepository, RecurringRuleRepository,
                          TransactionRepository)
from services.forecasting import MonthSnapshot, SpendingForecaster
from services.goal_tracker import GoalTracker
from services.recurring_generator import RecurringGenerator
from services.suggestion_engine import CutCandidate, SuggestionEngine

HISTORY_MONTHS = 6
TAIL_DAYS = 7          # the weighted average looks at the last 7 days


def run_recurring(user_id: int, today: date) -> int:
    """Create any recurring payments that have fallen due (E2)."""
    conn = db.get_db()
    rules = RecurringRuleRepository(conn)
    due = RecurringGenerator().due(rules.list_for_user(user_id, active_only=True), today)
    txns = TransactionRepository(conn)
    for rule, month, txn in due:
        txns.add(txn)
        rules.mark_generated(rule.id, month)
    if due:
        flash(f"Added {len(due)} recurring payment{'s' if len(due) != 1 else ''} "
              f"(e.g. “{due[0][2].description}”).", "info")
    return len(due)


def forecast_bundle(user, today: date) -> dict:
    """Everything the forecast, dashboard and suggestions need for this month."""
    conn = db.get_db()
    month = Month.from_date(today)
    txns = TransactionRepository(conn)
    budget = BudgetRepository(conn).get_for_month(user.id, month)
    expenses = CategoryRepository(conn).list_for_user(user.id, "expense")
    fixed_ids = {c.id for c in expenses if c.spending_type == "fixed"}
    spend = txns.spend_by_category(user.id, month)
    totals = txns.totals_for_month(user.id, month)

    # Known payments still to come: unpaid part of each fixed cost, plus
    # recurring payments (in other categories) due later this month.
    upcoming = 0
    for c in expenses:
        if c.id in fixed_ids:
            reference = (budget.limit_for(c.id) if budget else None) or c.floor_paisa
            upcoming += max(reference - spend.get(c.id, 0), 0)
    rules = RecurringRuleRepository(conn).list_for_user(user.id, active_only=True)
    upcoming += RecurringGenerator.upcoming_this_month(rules, today, fixed_ids)

    income = max(totals["income"], user.monthly_income_paisa)
    previous = month.previous()
    snapshot = MonthSnapshot(month.days, today.day,
                             txns.daily_totals(user.id, month)[:today.day],
                             txns.daily_totals(user.id, month, fixed_ids)[:today.day],
                             upcoming, income, budget.total_limit_paisa if budget else None,
                             txns.daily_totals(user.id, previous, fixed_ids)[-TAIL_DAYS:])

    past = [m for m in txns.months_with_data(user.id) if m < month][:HISTORY_MONTHS]
    history = [(txns.daily_totals(user.id, m), txns.daily_totals(user.id, m, fixed_ids))
               for m in past]
    forecaster = SpendingForecaster()
    results = forecaster.forecast_all(snapshot)
    errors = forecaster.backtest(history)
    chosen = forecaster.choose(results, errors)

    target = budget.savings_target_paisa if budget else user.savings_target_paisa
    engine = SuggestionEngine()
    # Early in the month, also look at the last days of last month.
    tail_days = max(TAIL_DAYS - today.day, 0)
    tail = {}
    if tail_days:
        tail = txns.spend_by_category_between(
            user.id, previous.last_day.replace(day=previous.days - tail_days + 1), previous.last_day)
    candidates = [CutCandidate(c.id, c.name, c.spending_type, spend.get(c.id, 0),
                               engine.project(spend.get(c.id, 0), today.day, month.days,
                                              tail.get(c.id, 0), tail_days),
                               c.floor_paisa, budget.limit_for(c.id) if budget else None)
                  for c in expenses if c.is_cuttable]
    plan = engine.plan(target - chosen.predicted_savings, candidates, snapshot.days_left)

    return {"month": month, "snapshot": snapshot, "results": results, "errors": errors,
            "chosen": chosen, "target": target, "plan": plan, "budget": budget,
            "months_tested": len([h for h in history if sum(h[0]) > 0])}


def goal_progress(user, goal, today: date, fallback_monthly: int | None):
    """GoalTracker.progress() with the monthly nets from the database."""
    conn = db.get_db()
    rows = TransactionRepository(conn).monthly_totals(user.id, goal.start_month,
                                                      Month.from_date(today))
    nets = GoalTracker.net_by_month(rows)
    return GoalTracker().progress(goal, nets, today, fallback_monthly)
