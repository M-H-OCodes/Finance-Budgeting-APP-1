"""SQL for the transactions table and the monthly-totals view."""
from datetime import date

from models.month import Month
from models.transaction import Transaction
from repositories.base_repository import BaseRepository

# Every transaction is read together with its category (INNER JOIN), so the
# page knows its name, colour, icon and whether it is income or expense.
_SELECT = """SELECT t.*, c.name AS category_name, c.kind AS category_kind,
                    c.colour AS category_colour, c.icon AS category_icon
             FROM transactions AS t
             JOIN categories AS c ON c.id = t.category_id"""


class TransactionRepository(BaseRepository):
    """Create, read, update and delete transactions, plus monthly totals."""

    def add(self, txn: Transaction) -> int:
        now = self._now()
        cursor = self._execute(
            """INSERT INTO transactions (user_id, category_id, recurring_rule_id,
                   amount_paisa, txn_date, description, client_uuid, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (txn.user_id, txn.category_id, txn.recurring_rule_id, txn.amount_paisa,
             txn.txn_date.isoformat(), txn.description, txn.client_uuid, now, now),
        )
        return cursor.lastrowid

    def update(self, txn: Transaction) -> None:
        self._execute(
            """UPDATE transactions
               SET category_id = ?, amount_paisa = ?, txn_date = ?, description = ?,
                   updated_at = ?
               WHERE id = ? AND user_id = ?""",
            (txn.category_id, txn.amount_paisa, txn.txn_date.isoformat(),
             txn.description, self._now(), txn.id, txn.user_id),
        )

    def delete(self, user_id: int, txn_id: int) -> bool:
        """Delete one transaction. Returns False if it did not exist (or is
        someone else's: the user_id condition stops that)."""
        cursor = self._execute("DELETE FROM transactions WHERE id = ? AND user_id = ?",
                               (txn_id, user_id))
        return cursor.rowcount == 1

    def get(self, user_id: int, txn_id: int) -> Transaction | None:
        row = self._fetch_one(_SELECT + " WHERE t.id = ? AND t.user_id = ?", (txn_id, user_id))
        return Transaction.from_row(row) if row else None

    def list_for_month(self, user_id: int, month: Month) -> list[Transaction]:
        """All transactions in a month, newest first.

        BETWEEN on ISO date text works because "2026-12-01" < "2026-12-31"
        as text, and it can use the (user_id, txn_date) index.
        """
        rows = self._fetch_all(
            _SELECT + """ WHERE t.user_id = ? AND t.txn_date BETWEEN ? AND ?
                          ORDER BY t.txn_date DESC, t.id DESC""",
            (user_id, month.first_day.isoformat(), month.last_day.isoformat()),
        )
        return [Transaction.from_row(r) for r in rows]

    def recent(self, user_id: int, limit: int = 5) -> list[Transaction]:
        rows = self._fetch_all(
            _SELECT + " WHERE t.user_id = ? ORDER BY t.txn_date DESC, t.id DESC LIMIT ?",
            (user_id, limit),
        )
        return [Transaction.from_row(r) for r in rows]

    def spend_by_category(self, user_id: int, month: Month) -> dict[int, int]:
        """{category_id: total paisa} of EXPENSES in a month, from the view."""
        rows = self._fetch_all(
            """SELECT category_id, total_paisa FROM v_monthly_category_totals
               WHERE user_id = ? AND month = ? AND kind = 'expense'""",
            (user_id, month.key),
        )
        return {r["category_id"]: r["total_paisa"] for r in rows}

    def totals_for_month(self, user_id: int, month: Month) -> dict[str, int]:
        """{"income": paisa, "expense": paisa} for a month.

        GROUP BY kind adds the view's rows up into one total per kind.
        """
        rows = self._fetch_all(
            """SELECT kind, SUM(total_paisa) AS total FROM v_monthly_category_totals
               WHERE user_id = ? AND month = ? GROUP BY kind""",
            (user_id, month.key),
        )
        totals = {"income": 0, "expense": 0}
        for r in rows:
            totals[r["kind"]] = r["total"]
        return totals

    # ------------------------------------------------------------------
    # Daily and monthly aggregates (charts, forecasting, history)
    # ------------------------------------------------------------------
    def daily_category_totals(self, user_id: int, month: Month) -> list[tuple[int, int, int]]:
        """[(day_number, category_id, paisa)] of EXPENSES, one row per day and
        category. substr(txn_date, 9, 2) is the DD part of YYYY-MM-DD."""
        rows = self._fetch_all(
            """SELECT CAST(substr(t.txn_date, 9, 2) AS INTEGER) AS day,
                      t.category_id AS category_id, SUM(t.amount_paisa) AS total
               FROM transactions AS t
               JOIN categories AS c ON c.id = t.category_id
               WHERE t.user_id = ? AND c.kind = 'expense' AND t.txn_date BETWEEN ? AND ?
               GROUP BY day, t.category_id
               ORDER BY day""",
            (user_id, month.first_day.isoformat(), month.last_day.isoformat()),
        )
        return [(r["day"], r["category_id"], r["total"]) for r in rows]

    def daily_totals(self, user_id: int, month: Month,
                     exclude: set[int] | None = None) -> list[int]:
        """Expense total for every day of the month (index 0 = day 1),
        optionally leaving out some categories (e.g. fixed costs)."""
        days = [0] * month.days
        for day, category_id, total in self.daily_category_totals(user_id, month):
            if not exclude or category_id not in exclude:
                days[day - 1] += total
        return days

    def monthly_totals(self, user_id: int, first: Month, last: Month) -> list:
        """Rows (month, category_id, kind, total_paisa) from the view for a
        range of months. "YYYY-MM" text compares in date order."""
        return self._fetch_all(
            """SELECT month, category_id, kind, total_paisa FROM v_monthly_category_totals
               WHERE user_id = ? AND month BETWEEN ? AND ?
               ORDER BY month""",
            (user_id, first.key, last.key),
        )

    def months_with_data(self, user_id: int) -> list[Month]:
        """Every month that has at least one transaction, newest first."""
        rows = self._fetch_all(
            """SELECT DISTINCT month FROM v_monthly_category_totals
               WHERE user_id = ? ORDER BY month DESC""",
            (user_id,),
        )
        return [Month.from_key(r["month"]) for r in rows]

    def spend_by_category_between(self, user_id: int, start: date, end: date) -> dict[int, int]:
        """{category_id: paisa} of expenses between two dates (inclusive)."""
        rows = self._fetch_all(
            """SELECT t.category_id AS category_id, SUM(t.amount_paisa) AS total
               FROM transactions AS t JOIN categories AS c ON c.id = t.category_id
               WHERE t.user_id = ? AND c.kind = 'expense' AND t.txn_date BETWEEN ? AND ?
               GROUP BY t.category_id""",
            (user_id, start.isoformat(), end.isoformat()),
        )
        return {r["category_id"]: r["total"] for r in rows}

    # ------------------------------------------------------------------
    # Search, undo and offline sync
    # ------------------------------------------------------------------
    def all_for_user(self, user_id: int) -> list[Transaction]:
        """Every transaction of a user, newest first (SearchService filters
        and sorts this list in Python)."""
        rows = self._fetch_all(
            _SELECT + " WHERE t.user_id = ? ORDER BY t.txn_date DESC, t.id DESC", (user_id,))
        return [Transaction.from_row(r) for r in rows]

    def restore(self, txn: Transaction) -> None:
        """Put a deleted transaction back with its ORIGINAL id (undo, E3).
        AUTOINCREMENT never reuses ids, so the old id is still free."""
        now = self._now()
        self._execute(
            """INSERT INTO transactions (id, user_id, category_id, recurring_rule_id, amount_paisa,
                   txn_date, description, client_uuid, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (txn.id, txn.user_id, txn.category_id, txn.recurring_rule_id, txn.amount_paisa,
             txn.txn_date.isoformat(), txn.description, txn.client_uuid,
             txn.created_at or now, now),
        )

    def client_uuid_exists(self, client_uuid: str) -> bool:
        """True if an offline transaction with this id was already synced."""
        return self._fetch_one("SELECT 1 FROM transactions WHERE client_uuid = ?",
                               (client_uuid,)) is not None
