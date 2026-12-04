"""SQL for the recurring_rules table (E2)."""
from models.month import Month
from models.recurring_rule import RecurringRule
from repositories.base_repository import BaseRepository

_SELECT = """SELECT r.*, c.name AS category_name, c.kind AS category_kind
             FROM recurring_rules AS r JOIN categories AS c ON c.id = r.category_id"""


class RecurringRuleRepository(BaseRepository):
    """Create, list, edit and delete repeating payments."""

    def list_for_user(self, user_id: int, active_only: bool = False) -> list[RecurringRule]:
        sql = _SELECT + " WHERE r.user_id = ?"
        if active_only:
            sql += " AND r.is_active = 1"
        rows = self._fetch_all(sql + " ORDER BY r.day_of_month, r.id", (user_id,))
        return [RecurringRule.from_row(r) for r in rows]

    def get(self, user_id: int, rule_id: int) -> RecurringRule | None:
        row = self._fetch_one(_SELECT + " WHERE r.id = ? AND r.user_id = ?", (rule_id, user_id))
        return RecurringRule.from_row(row) if row else None

    def add(self, rule: RecurringRule) -> int:
        cursor = self._execute(
            """INSERT INTO recurring_rules (user_id, category_id, amount_paisa, description,
                   day_of_month, start_month, end_month, last_generated_month, is_active)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (rule.user_id, rule.category_id, rule.amount_paisa, rule.description,
             rule.day_of_month, rule.start_month.key,
             rule.end_month.key if rule.end_month else None,
             rule.last_generated_month.key if rule.last_generated_month else None,
             int(rule.is_active)))
        return cursor.lastrowid

    def update(self, rule: RecurringRule) -> None:
        self._execute(
            """UPDATE recurring_rules SET category_id = ?, amount_paisa = ?, description = ?,
                   day_of_month = ?, end_month = ?, is_active = ?
               WHERE id = ? AND user_id = ?""",
            (rule.category_id, rule.amount_paisa, rule.description, rule.day_of_month,
             rule.end_month.key if rule.end_month else None, int(rule.is_active),
             rule.id, rule.user_id))

    def delete(self, user_id: int, rule_id: int) -> None:
        """Past transactions stay (their recurring_rule_id becomes NULL)."""
        self._execute("DELETE FROM recurring_rules WHERE id = ? AND user_id = ?",
                      (rule_id, user_id))

    def mark_generated(self, rule_id: int, month: Month) -> None:
        self._execute("UPDATE recurring_rules SET last_generated_month = ? WHERE id = ?",
                      (month.key, rule_id))
