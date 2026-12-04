"""Month-to-month comparison (SC8) and spending insights (E7)."""
from dataclasses import dataclass

from models.category import Category
from models.money import Money
from models.month import Month


@dataclass
class ComparisonRow:
    name: str
    colour: str
    icon: str
    values: list[int]            # one total per month, oldest -> newest
    change: float | None         # % change of the newest month vs the one before


@dataclass
class Comparison:
    months: list[Month]
    rows: list[ComparisonRow]
    expense_totals: list[int]
    income_totals: list[int]

    @property
    def nets(self) -> list[int]:
        return [i - e for i, e in zip(self.income_totals, self.expense_totals)]


class HistoryService:
    """Pivots monthly totals into a category x month table, and writes
    plain-language comparisons."""

    @staticmethod
    def percent_change(old: int, new: int) -> float | None:
        """(new - old) / old x 100. None when there is nothing to compare to."""
        if old == 0:
            return None
        return (new - old) * 100 / old

    def comparison(self, months: list[Month], rows, categories: list[Category]) -> Comparison:
        """Build the comparison table.

        Pseudocode:
            grid <- empty table, one row per expense category, one column per month
            FOR each (month, category, kind, total) row from the database VIEW:
                put total in grid[category][month]; add it to that month's
                income or expense total
            drop categories that are zero in every month
        """
        index = {m: i for i, m in enumerate(months)}
        grid: dict[int, list[int]] = {}
        expense = [0] * len(months)
        income = [0] * len(months)
        for row in rows:
            m = Month.from_key(row["month"])
            if m not in index:
                continue
            col = index[m]
            if row["kind"] == "income":
                income[col] += row["total_paisa"]
            else:
                expense[col] += row["total_paisa"]
                grid.setdefault(row["category_id"], [0] * len(months))[col] += row["total_paisa"]

        table = []
        for c in categories:
            if c.kind != "expense" or c.id not in grid:
                continue
            values = grid[c.id]
            change = self.percent_change(values[-2], values[-1]) if len(values) >= 2 else None
            table.append(ComparisonRow(c.name, c.colour, c.icon_char, values, change))
        table.sort(key=lambda r: r.values[-1], reverse=True)
        return Comparison(months, table, expense, income)

    def insights(self, current: dict[int, int], previous: dict[int, int],
                 names: dict[int, str], limit: int = 3, min_change: float = 10.0) -> list[str]:
        """Sentences like "You spent 23% more on Food than last month".

        Compares the same number of days in both months so it is fair: the
        5th of this month is compared with the 1st-5th of last month.
        Only changes of at least `min_change` % (and Rs 100) are mentioned,
        biggest first.
        """
        found = []
        for category_id, name in names.items():
            old, new = previous.get(category_id, 0), current.get(category_id, 0)
            change = self.percent_change(old, new)
            if change is None or abs(change) < min_change or abs(new - old) < 10_000:
                continue
            found.append((abs(change), change, name, new - old))
        found.sort(reverse=True)
        sentences = []
        for _, change, name, diff in found[:limit]:
            direction = "more" if change > 0 else "less"
            sentences.append(f"You spent {abs(change):.0f}% {direction} on {name} than by this "
                             f"time last month ({Money.format(abs(diff))} {direction}).")
        return sentences
