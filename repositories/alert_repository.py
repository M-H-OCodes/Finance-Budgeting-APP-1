"""SQL for the alerts table."""
from models.alert import Alert
from repositories.base_repository import BaseRepository

_SELECT = """SELECT a.*, c.name AS category_name, c.icon AS category_icon,
                    c.spending_type = 'fixed' AS is_fixed
             FROM alerts AS a
             JOIN categories AS c ON c.id = a.category_id"""


class AlertRepository(BaseRepository):
    """Store alerts and read them back for banners, badge and alert centre."""

    def insert_if_new(self, alert: Alert) -> bool:
        """Save an alert unless the same (category, month, threshold) exists.

        INSERT OR IGNORE lets the UNIQUE constraint do the duplicate check:
        a repeat is silently skipped and rowcount is 0. This is the
        database-level guarantee for "never the same alert twice" (SC6).
        """
        cursor = self._execute(
            """INSERT OR IGNORE INTO alerts (user_id, category_id, month, threshold,
                                             spent_paisa, limit_paisa, is_read, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (alert.user_id, alert.category_id, alert.month, alert.threshold,
             alert.spent_paisa, alert.limit_paisa, int(alert.is_read), self._now()),
        )
        return cursor.rowcount == 1

    def fired_keys(self, user_id: int, month_key: str) -> set[tuple[int, int]]:
        """{(category_id, threshold)} already fired this month."""
        rows = self._fetch_all(
            "SELECT category_id, threshold FROM alerts WHERE user_id = ? AND month = ?",
            (user_id, month_key),
        )
        return {(r["category_id"], r["threshold"]) for r in rows}

    def list_for_month(self, user_id: int, month_key: str) -> list[Alert]:
        rows = self._fetch_all(
            _SELECT + """ WHERE a.user_id = ? AND a.month = ?
                          ORDER BY a.threshold DESC, a.created_at DESC""",
            (user_id, month_key),
        )
        return [self._build(r) for r in rows]

    def highest_per_category(self, user_id: int, month_key: str, limit: int = 3) -> list[Alert]:
        """For each category, only its HIGHEST alert this month (the 75% one
        makes the 25% and 50% ones irrelevant), newest first.

        The subquery finds MAX(threshold) per category with GROUP BY; the
        outer query keeps only the rows that match it.
        """
        rows = self._fetch_all(
            _SELECT + """ WHERE a.user_id = ? AND a.month = ?
                            AND a.threshold = (SELECT MAX(b.threshold) FROM alerts AS b
                                               WHERE b.user_id = a.user_id AND b.month = a.month
                                                 AND b.category_id = a.category_id)
                          ORDER BY a.id DESC LIMIT ?""",
            (user_id, month_key, limit),
        )
        return [self._build(r) for r in rows]

    def unread(self, user_id: int, min_threshold: int = 25) -> list[Alert]:
        """Unread alerts at or above a threshold, most serious first."""
        rows = self._fetch_all(
            _SELECT + """ WHERE a.user_id = ? AND a.is_read = 0 AND a.threshold >= ?
                          ORDER BY a.threshold DESC, a.id DESC""",
            (user_id, min_threshold),
        )
        return [self._build(r) for r in rows]

    def unread_count(self, user_id: int) -> int:
        row = self._fetch_one(
            "SELECT COUNT(*) AS n FROM alerts WHERE user_id = ? AND is_read = 0", (user_id,)
        )
        return row["n"]

    def mark_read(self, user_id: int, alert_id: int) -> None:
        self._execute("UPDATE alerts SET is_read = 1 WHERE id = ? AND user_id = ?",
                      (alert_id, user_id))

    def mark_all_read(self, user_id: int) -> None:
        self._execute("UPDATE alerts SET is_read = 1 WHERE user_id = ?", (user_id,))

    @staticmethod
    def _build(row) -> Alert:
        return Alert(row["user_id"], row["category_id"], row["month"], row["threshold"],
                     row["spent_paisa"], row["limit_paisa"], row["is_read"], row["created_at"],
                     row["id"], row["category_name"], row["category_icon"], row["is_fixed"])
