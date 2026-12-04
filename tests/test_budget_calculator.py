"""Tests for services/budget_calculator.py (SC4)."""
import math

import pytest

from models.budget import Budget
from models.category import Category
from models.month import Month
from services.budget_calculator import BudgetCalculator

calc = BudgetCalculator()


def cats():
    return [Category(1, "Food", "expense", "#C2410C", "food", id=1),
            Category(1, "Fuel", "expense", "#0369A1", "fuel", id=2),
            Category(1, "Fun", "expense", "#A21CAF", "film", id=3),
            Category(1, "Stipend", "income", "#047857", "wallet", id=4)]


@pytest.mark.parametrize("spent, limit, expected", [
    (0, 1000, 0.0), (250, 1000, 25.0), (1000, 1000, 100.0), (1500, 1000, 150.0),
    (0, None, None),           # no limit
    (0, 0, 0.0),               # limit 0, nothing spent
])
def test_percent_used(spent, limit, expected):
    assert calc.percent_used(spent, limit) == expected


def test_any_spending_on_a_zero_limit_is_over():
    assert math.isinf(calc.percent_used(1, 0))
    assert calc.status(calc.percent_used(1, 0)) == "over"


@pytest.mark.parametrize("percent, status", [
    (None, "none"), (0, "ok"), (74.99, "ok"), (75, "warning"), (99.9, "warning"),
    (100, "full"), (100.01, "over"), (130, "over"),
])
def test_status_boundaries(percent, status):
    assert calc.status(percent) == status


def test_lines_calculate_remaining_and_sort_by_percent():
    budget = Budget(1, Month(2026, 12), 3_000_000, 0, {1: 1_000_000, 2: 500_000})
    spend = {1: 250_000, 2: 450_000, 3: 80_000}
    lines = calc.lines(budget, cats(), spend)

    assert [l.category.name for l in lines] == ["Fuel", "Food", "Fun"]   # 90%, 25%, no limit
    fuel, food, fun = lines
    assert fuel.remaining_paisa == 50_000 and fuel.status == "warning"
    assert food.remaining_paisa == 750_000 and food.status == "ok"
    assert fun.limit_paisa is None and fun.status == "none"


def test_lines_skip_income_and_unused_unlimited_categories():
    budget = Budget(1, Month(2026, 12), 3_000_000, 0, {1: 1_000_000})
    names = [l.category.name for l in calc.lines(budget, cats(), {4: 4_000_000})]
    assert names == ["Food"]


def test_overspent_category_has_negative_remaining():
    budget = Budget(1, Month(2026, 12), 3_000_000, 0, {1: 100_000})
    (line,) = calc.lines(budget, cats(), {1: 130_000})
    assert line.remaining_paisa == -30_000 and line.status == "over"


def test_overall_summary():
    budget = Budget(1, Month(2026, 12), 3_500_000, 500_000, {1: 2_000_000, 2: 2_000_000})
    o = calc.overall(budget, 2_800_000)
    assert o.remaining_paisa == 700_000
    assert o.percent == 80.0 and o.status == "warning"
    assert o.unallocated_paisa == -500_000


def test_projected_percent():
    assert calc.projected_percent(700, 1000, 100) == 80.0


def test_fixed_cost_statuses():
    assert calc.status(100, fixed=True) == "paid"
    assert calc.status(80, fixed=True) == "ok"          # no 75% warning for rent
    assert calc.status(110, fixed=True) == "over"
