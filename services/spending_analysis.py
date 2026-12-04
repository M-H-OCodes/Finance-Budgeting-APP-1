"""Numbers behind the charts (SC5) and dashboard (SC10).

Chart.js only DRAWS; every figure it shows is calculated here in Python.
"""
from dataclasses import dataclass

from models.category import Category
from services.budget_calculator import BudgetLine


@dataclass
class Slice:
    """One category's share of the month's spending."""
    category_id: int
    name: str
    colour: str
    icon: str
    paisa: int
    percent: float


class SpendingAnalyzer:
    """Turns raw totals into chart-ready series."""

    @staticmethod
    def breakdown(categories: list[Category], spend: dict[int, int]) -> list[Slice]:
        """Spending per category with its share of the total, largest first
        (doughnut chart). Categories with no spending are left out."""
        total = sum(spend.values())
        slices = [Slice(c.id, c.name, c.colour, c.icon_char, spend[c.id],
                        spend[c.id] * 100 / total if total else 0.0)
                  for c in categories if spend.get(c.id, 0) > 0]
        slices.sort(key=lambda s: s.paisa, reverse=True)
        return slices

    @staticmethod
    def top(slices: list[Slice], n: int = 3) -> list[Slice]:
        """The n biggest spending categories (dashboard "Top 3")."""
        return slices[:n]

    @staticmethod
    def cumulative(daily: list[int]) -> list[int]:
        """Running total: [100, 0, 50] -> [100, 100, 150].

        Pseudocode:
            total <- 0
            FOR each day's amount a:  total <- total + a ; append total
        """
        result, total = [], 0
        for amount in daily:
            total += amount
            result.append(total)
        return result

    @staticmethod
    def ideal_burn(total_limit: int, days: int) -> list[int]:
        """The straight "burn rate" line: spending evenly so the budget lasts
        exactly to the last day. Day d should have spent limit x d / days."""
        return [total_limit * d // days for d in range(1, days + 1)]

    def burn_chart(self, daily: list[int], days_in_month: int, up_to_day: int,
                   total_limit: int | None) -> dict:
        """Cumulative actual spending (only up to today) vs the ideal line."""
        actual = self.cumulative(daily[:up_to_day])
        return {
            "labels": list(range(1, days_in_month + 1)),
            "actual": actual + [None] * (days_in_month - len(actual)),
            "ideal": self.ideal_burn(total_limit, days_in_month) if total_limit else [],
        }

    @staticmethod
    def budget_vs_actual(lines: list[BudgetLine]) -> dict:
        """Bar chart series for categories that have a limit."""
        with_limit = [l for l in lines if l.limit_paisa is not None]
        return {
            "labels": [l.category.name for l in with_limit],
            "budget": [l.limit_paisa for l in with_limit],
            "actual": [l.spent_paisa for l in with_limit],
            "colours": [l.category.colour for l in with_limit],
        }
