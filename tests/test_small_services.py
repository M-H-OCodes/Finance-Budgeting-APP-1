"""Tests for the smaller services: analysis, history, undo stack,
recurring generator and report exporter."""
import json
from datetime import date

import pytest

from models.category import Category
from models.month import Month
from models.recurring_rule import RecurringRule
from models.transaction import Transaction
from models.user import User
from services.history_service import HistoryService
from services.recurring_generator import RecurringGenerator
from services.report_exporter import BackupError, ReportExporter
from services.spending_analysis import SpendingAnalyzer
from services.undo_stack import UndoStack

FOOD = Category(1, "Food", "expense", "#C2410C", "food", id=1)
FUN = Category(1, "Fun", "expense", "#A21CAF", "film", id=2)
PAY = Category(1, "Stipend", "income", "#047857", "wallet", id=3)


# ---------------- SpendingAnalyzer (SC5, SC10) -------------------------------
def test_breakdown_percentages_and_top():
    a = SpendingAnalyzer()
    slices = a.breakdown([FOOD, FUN], {1: 3000, 2: 1000})
    assert [(s.name, s.percent) for s in slices] == [("Food", 75.0), ("Fun", 25.0)]
    assert [s.name for s in a.top(slices, 1)] == ["Food"]


def test_cumulative_and_ideal_line():
    a = SpendingAnalyzer()
    assert a.cumulative([100, 0, 50]) == [100, 100, 150]
    assert a.ideal_burn(3000, 3) == [1000, 2000, 3000]
    chart = a.burn_chart([100, 0, 50, 70], 4, 2, 400)
    assert chart["actual"] == [100, 100, None, None] and chart["ideal"] == [100, 200, 300, 400]


# ---------------- HistoryService (SC8, E7) -----------------------------------
def test_comparison_table_pivots_months():
    months = [Month(2026, 10), Month(2026, 11)]
    rows = [{"month": "2026-10", "category_id": 1, "kind": "expense", "total_paisa": 1000},
            {"month": "2026-11", "category_id": 1, "kind": "expense", "total_paisa": 1500},
            {"month": "2026-11", "category_id": 3, "kind": "income", "total_paisa": 9000}]
    table = HistoryService().comparison(months, rows, [FOOD, FUN, PAY])
    (row,) = table.rows
    assert row.values == [1000, 1500] and row.change == 50.0
    assert table.income_totals == [0, 9000] and table.nets == [-1000, 7500]


def test_insights_mention_big_changes_only():
    text = HistoryService().insights({1: 123_000, 2: 50_000}, {1: 100_000, 2: 49_000},
                                     {1: "Food", 2: "Fun"})
    assert text == ["You spent 23% more on Food than by this time last month (Rs 230 more)."]


def test_percent_change_without_a_baseline():
    assert HistoryService.percent_change(0, 500) is None


# ---------------- UndoStack (E3) ---------------------------------------------
def test_undo_stack_is_last_in_first_out():
    s = UndoStack()
    s.push("a"); s.push("b")
    assert s.peek() == "b" and s.pop() == "b" and s.pop() == "a" and s.is_empty()


def test_undo_stack_forgets_the_oldest_when_full():
    s = UndoStack(max_size=2)
    for item in "abc":
        s.push(item)
    assert s.to_list() == ["b", "c"] and len(s) == 2


def test_popping_an_empty_stack_raises():
    with pytest.raises(IndexError):
        UndoStack().pop()


# ---------------- RecurringGenerator (E2) ------------------------------------
def rule(day=5, start=Month(2026, 10), last=None, end=None, active=True):
    return RecurringRule(1, 1, 250_000, "Gym fee", day, start, end, last, active, id=9)


def test_catch_up_creates_every_missed_month_once():
    due = RecurringGenerator().due([rule()], date(2026, 12, 4))
    # October and November are due; December's 5th has not arrived yet.
    assert [m for _, m, _ in due] == [Month(2026, 10), Month(2026, 11)]
    assert due[0][2].txn_date == date(2026, 10, 5) and due[0][2].recurring_rule_id == 9


def test_catch_up_is_idempotent():
    assert RecurringGenerator().due([rule(last=Month(2026, 11))], date(2026, 12, 4)) == []


def test_day_31_is_clamped_to_short_months():
    assert rule(day=31).date_in(Month(2027, 2)) == date(2027, 2, 28)


def test_ended_or_paused_rules_do_nothing():
    assert RecurringGenerator().due([rule(end=Month(2026, 9))], date(2026, 12, 4)) == []
    assert RecurringGenerator().due([rule(active=False)], date(2026, 12, 4)) == []


def test_upcoming_this_month():
    assert RecurringGenerator.upcoming_this_month([rule(last=Month(2026, 11))], date(2026, 12, 4)) == 250_000
    assert RecurringGenerator.upcoming_this_month([rule(last=Month(2026, 12))], date(2026, 12, 4)) == 0


# ---------------- ReportExporter (E4) ----------------------------------------
def make_backup():
    user = User("ali", monthly_income_paisa=4_000_000, savings_target_paisa=500_000)
    txns = [Transaction(1, 1, 45_050, date(2026, 12, 3), "Biryani, extra raita", id=1,
                        category_name="Food", category_kind="expense")]
    return ReportExporter.build_backup(user, [FOOD, FUN, PAY], txns, [], [], [])


def test_csv_has_header_signs_and_quotes():
    txns = [Transaction(1, 1, 45_050, date(2026, 12, 3), "Biryani, extra raita",
                        category_name="Food", category_kind="expense")]
    lines = ReportExporter.to_csv(txns).splitlines()
    assert lines[0].startswith("Date (DD/MM/YYYY)")
    assert lines[1] == '03/12/2026,Expense,Food,"Biryani, extra raita",-450.50'


def test_backup_round_trip_validates():
    data = ReportExporter().parse_backup(make_backup(), 7, date(2026, 12, 4))
    assert len(data["categories"]) == 3 and data["transactions"][0].amount_paisa == 45_050


@pytest.mark.parametrize("mutate, message", [
    (lambda d: "not json", "not a valid JSON"),
    (lambda d: json.dumps({"app": "other"}), "not a Kifaro backup"),
    (lambda d: json.dumps({**json.loads(d), "version": 99}), "Unsupported backup version"),
    (lambda d: json.dumps({**json.loads(d), "transactions": [
        {"category_ref": 999, "amount_paisa": 5, "txn_date": "2026-12-01", "description": "x"}]}),
     "unknown category"),
    (lambda d: json.dumps({**json.loads(d), "transactions": [
        {"category_ref": 1, "amount_paisa": -5, "txn_date": "2026-12-01", "description": "x"}]}),
     "Amount must be more than zero"),
])
def test_bad_backups_are_rejected(mutate, message):
    with pytest.raises(BackupError) as info:
        ReportExporter().parse_backup(mutate(make_backup()), 7, date(2026, 12, 4))
    assert any(message in e for e in info.value.errors)


def full_backup():
    from models.budget import Budget
    from models.savings_goal import SavingsGoal
    user = User("ali", monthly_income_paisa=4_000_000, savings_target_paisa=500_000)
    budget = Budget(1, Month(2026, 12), 3_500_000, 500_000, {1: 1_200_000})
    goal = SavingsGoal(1, "Emergency fund", 20_000_000, date(2026, 9, 1), None, 1_500_000)
    rr = RecurringRule(1, 1, 250_000, "Gym fee", 5, Month(2026, 9), None, Month(2026, 11))
    sub = Category(1, "Tutoring", "income", "#0E7490", "teach", parent_id=3, id=4)
    return json.loads(ReportExporter.build_backup(user, [FOOD, FUN, PAY, sub], [], [budget], [goal], [rr]))


def test_full_backup_round_trip_with_every_section():
    data = ReportExporter().parse_backup(json.dumps(full_backup()), 7, date(2026, 12, 4))
    assert len(data["budgets"]) == len(data["goals"]) == len(data["rules"]) == 1
    assert data["budgets"][0].category_limits == {1: 1_200_000}
    assert data["categories"][4][1] == 3                   # sub-source keeps its parent ref


@pytest.mark.parametrize("section, change, message", [
    ("budgets", {"month": "2026-13"}, "invalid month"),
    ("budgets", {"limits": {"999": 5}}, "unknown category"),
    ("budgets", {"total_limit_paisa": 0}, "Total budget must be more than"),
    ("goals", {"start_date": "yesterday"}, "invalid date"),
    ("goals", {"target_paisa": 0}, "Goal amount must be more than"),
    ("recurring_rules", {"category_ref": 999}, "unknown category"),
    ("recurring_rules", {"day_of_month": 40}, "Day must be between 1 and 31"),
    ("recurring_rules", {"start_month": "soon"}, "invalid month"),
    ("categories", {"name": "Fun"}, "duplicate name"),
    ("categories", {"colour": "red"}, "Choose a colour"),
])
def test_each_backup_section_is_validated(section, change, message):
    data = full_backup()
    data[section][0].update(change)
    with pytest.raises(BackupError) as info:
        ReportExporter().parse_backup(json.dumps(data), 7, date(2026, 12, 4))
    assert any(message in e for e in info.value.errors)


def test_backup_with_wrong_shapes():
    data = full_backup()
    data["transactions"] = "not a list"
    data["settings"] = {"monthly_income_paisa": -1}
    with pytest.raises(BackupError) as info:
        ReportExporter().parse_backup(json.dumps(data), 7, date(2026, 12, 4))
    assert "'transactions' must be a list." in info.value.errors
    assert "Settings: monthly income is missing or invalid." in info.value.errors


def test_sub_source_under_an_expense_is_rejected():
    data = full_backup()
    data["categories"][3]["parent_ref"] = 1                # Food is an expense
    with pytest.raises(BackupError) as info:
        ReportExporter().parse_backup(json.dumps(data), 7, date(2026, 12, 4))
    assert any("invalid parent" in e for e in info.value.errors)
