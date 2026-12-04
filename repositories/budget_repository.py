"""SQL for the budgets and budget_limits tables."""
from models.budget import Budget
from models.month import Month
from repositories.base_repository import BaseRepository


class BudgetRepository(BaseRepository):
    """Load and save monthly budgets with their category limits."""

    def get_for_month(self, user_id: int, month: Month) -> Budget | None:
        row = self._fetch_one("SELECT * FROM budgets WHERE user_id = ? AND month = ?",
                              (user_id, month.key))
        return self._build(row) if row else None

    def list_for_user(self, user_id: int) -> list[Budget]:
        rows = self._fetch_all("SELECT * FROM budgets WHERE user_id = ? ORDER BY month", (user_id,))
        return [self._build(r) for r in rows]

    def latest_before(self, user_id: int, month: Month) -> Budget | None:
        """The most recent budget before `month` (for "Copy last month").
        "YYYY-MM" text sorts in date order, so < and ORDER BY work."""
        row = self._fetch_one(
            """SELECT * FROM budgets WHERE user_id = ? AND month < ?
               ORDER BY month DESC LIMIT 1""",
            (user_id, month.key),
        )
        return self._build(row) if row else None

    def save(self, budget: Budget) -> int:
        """Insert or replace the month's budget and its limits atomically.

        ON CONFLICT ... DO UPDATE is an "upsert": insert a new row, or update
        the existing one if (user_id, month) is already there.
        """
        with self.atomic():
            self._execute(
                """INSERT INTO budgets (user_id, month, total_limit_paisa, savings_target_paisa)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT (user_id, month) DO UPDATE SET
                       total_limit_paisa = excluded.total_limit_paisa,
                       savings_target_paisa = excluded.savings_target_paisa""",
                (budget.user_id, budget.month.key, budget.total_limit_paisa,
                 budget.savings_target_paisa),
            )
            budget_id = self._fetch_one(
                "SELECT id FROM budgets WHERE user_id = ? AND month = ?",
                (budget.user_id, budget.month.key),
            )["id"]
            # Simplest correct way to sync the limits: remove old, insert new.
            self._execute("DELETE FROM budget_limits WHERE budget_id = ?", (budget_id,))
            for category_id, limit in budget.category_limits.items():
                self._execute(
                    "INSERT INTO budget_limits (budget_id, category_id, limit_paisa) VALUES (?, ?, ?)",
                    (budget_id, category_id, limit),
                )
        return budget_id

    def _build(self, row) -> Budget:
        limits = self._fetch_all(
            "SELECT category_id, limit_paisa FROM budget_limits WHERE budget_id = ?",
            (row["id"],),
        )
        return Budget(row["user_id"], Month.from_key(row["month"]), row["total_limit_paisa"],
                      row["savings_target_paisa"],
                      {r["category_id"]: r["limit_paisa"] for r in limits}, row["id"])
