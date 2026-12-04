"""Remaining-budget calculations (SC4)."""
import math
from dataclasses import dataclass

from models.budget import Budget
from models.category import Category

# Percent at which the bar turns amber (agreed with the client).
WARNING_PERCENT = 75


@dataclass
class BudgetLine:
    """One row of the budget screen: a category, its limit and its spending."""
    category: Category
    limit_paisa: int | None        # None = no limit set for this category
    spent_paisa: int
    remaining_paisa: int | None    # negative = overspent
    percent: float | None          # None when there is no limit
    status: str                    # "none", "ok", "warning", "full", "paid" or "over"


@dataclass
class OverallSummary:
    """The whole month at a glance."""
    total_limit_paisa: int
    spent_paisa: int
    remaining_paisa: int
    percent: float
    status: str
    unallocated_paisa: int         # total minus the sum of category limits


class BudgetCalculator:
    """Works out what is left in each category and overall.

    Nothing is stored: every figure is recalculated from the transactions
    each time a page loads. That is why remaining budget is "updated on
    every change" (SC4) automatically, with no risk of a stale total.
    """

    @staticmethod
    def percent_used(spent: int, limit: int | None) -> float | None:
        """spent / limit x 100. A limit of 0 means "plan to spend nothing", so
        any spending at all counts as infinitely over."""
        if limit is None:
            return None
        if limit == 0:
            return 0.0 if spent == 0 else math.inf
        return spent * 100 / limit

    @staticmethod
    def status(percent: float | None, fixed: bool = False) -> str:
        """Traffic-light status for a percent used.

        A fixed cost at exactly 100% is simply "paid"; it only becomes a
        problem if it goes over (the price went up)."""
        if fixed and percent is not None:
            if percent > 100:
                return "over"
            return "paid" if percent == 100 else "ok"
        if percent is None:
            return "none"
        if percent > 100:
            return "over"
        if percent == 100:
            return "full"          # exactly used up: not over, but nothing left
        if percent >= WARNING_PERCENT:
            return "warning"
        return "ok"

    def lines(self, budget: Budget | None, categories: list[Category],
              spend: dict[int, int]) -> list[BudgetLine]:
        """One BudgetLine per expense category that has a limit or spending.

        Pseudocode:
            FOR each expense category c:
                limit <- budget limit for c (or NONE)
                spent <- spend[c] (or 0)
                IF limit is NONE and spent = 0: skip (nothing to show)
                remaining <- limit - spent      (NONE if no limit)
                percent   <- spent / limit x 100
                add line(c, limit, spent, remaining, percent, status(percent))
            sort lines: highest percent first, then most spent
        """
        result = []
        for category in categories:
            if category.kind != "expense":
                continue
            limit = budget.limit_for(category.id) if budget else None
            spent = spend.get(category.id, 0)
            if limit is None and spent == 0:
                continue
            percent = self.percent_used(spent, limit)
            remaining = None if limit is None else limit - spent
            fixed = category.spending_type == "fixed"
            result.append(BudgetLine(category, limit, spent, remaining, percent,
                                     self.status(percent, fixed)))
        # Categories without a limit sort as -1 so they go to the bottom.
        result.sort(key=lambda line: (line.percent if line.percent is not None else -1,
                                      line.spent_paisa), reverse=True)
        return result

    def overall(self, budget: Budget, total_spent: int) -> OverallSummary:
        """Total limit vs total spent for the month."""
        percent = self.percent_used(total_spent, budget.total_limit_paisa)
        return OverallSummary(budget.total_limit_paisa, total_spent,
                              budget.total_limit_paisa - total_spent, percent,
                              self.status(percent), budget.unallocated_paisa())

    def projected_percent(self, spent: int, limit: int | None, extra: int) -> float | None:
        """Percent used if `extra` more were spent. Used to warn BEFORE saving."""
        return self.percent_used(spent + extra, limit)
