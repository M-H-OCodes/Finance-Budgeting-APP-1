"""Restore a validated backup (E4): replace ALL of one user's data at once."""
from repositories.base_repository import BaseRepository


class BackupRepository(BaseRepository):
    """Writes the cleaned data from ReportExporter.parse_backup()."""

    def replace_all(self, user_id: int, data: dict) -> dict[str, int]:
        """Delete the user's data and insert the backup, as ONE transaction.

        If anything fails half-way, rollback() puts every table back exactly
        as it was, so a bad restore can never leave the account half-empty.
        Category "ref" numbers from the file are mapped to the new ids.
        """
        counts = {}
        with self.atomic():
            # Delete children before parents so foreign keys stay valid.
            for table in ("alerts", "transactions", "recurring_rules", "budgets", "savings_goals"):
                self._execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))  # table names are fixed above, not user input
            self._execute("DELETE FROM categories WHERE user_id = ? AND parent_id IS NOT NULL", (user_id,))
            self._execute("DELETE FROM categories WHERE user_id = ?", (user_id,))

            settings = data["settings"]
            self._execute("UPDATE users SET monthly_income_paisa = ?, savings_target_paisa = ? WHERE id = ?",
                          (settings["monthly_income_paisa"], settings["savings_target_paisa"], user_id))

            new_id = {}
            # Parents (parent_ref is None) first, so children can point at them.
            ordered = sorted(data["categories"].items(), key=lambda kv: kv[1][1] is not None)
            for ref, (c, parent_ref) in ordered:
                new_id[ref] = self._execute(
                    """INSERT INTO categories (user_id, name, kind, colour, icon, spending_type,
                                               floor_paisa, parent_id, is_default)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                    (user_id, c.name, c.kind, c.colour, c.icon, c.spending_type, c.floor_paisa,
                     new_id.get(parent_ref))).lastrowid
            now = self._now()
            for t in data["transactions"]:
                self._execute(
                    """INSERT INTO transactions (user_id, category_id, amount_paisa, txn_date,
                                                 description, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, new_id[t.category_id], t.amount_paisa, t.txn_date.isoformat(),
                     t.description, now, now))
            for b in data["budgets"]:
                budget_id = self._execute(
                    """INSERT INTO budgets (user_id, month, total_limit_paisa, savings_target_paisa)
                       VALUES (?, ?, ?, ?)""",
                    (user_id, b.month.key, b.total_limit_paisa, b.savings_target_paisa)).lastrowid
                for ref, limit in b.category_limits.items():
                    self._execute("INSERT INTO budget_limits (budget_id, category_id, limit_paisa) VALUES (?, ?, ?)",
                                  (budget_id, new_id[ref], limit))
            for g in data["goals"]:
                self._execute(
                    """INSERT INTO savings_goals (user_id, name, target_paisa, already_saved_paisa,
                                                  start_date, target_date, status)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, g.name, g.target_paisa, g.already_saved_paisa, g.start_date.isoformat(),
                     g.target_date.isoformat() if g.target_date else None, g.status))
            for r in data["rules"]:
                self._execute(
                    """INSERT INTO recurring_rules (user_id, category_id, amount_paisa, description,
                           day_of_month, start_month, end_month, last_generated_month, is_active)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (user_id, new_id[r.category_id], r.amount_paisa, r.description, r.day_of_month,
                     r.start_month.key, r.end_month.key if r.end_month else None,
                     r.last_generated_month.key if r.last_generated_month else None, int(r.is_active)))
            counts = {k: len(data[k]) for k in ("categories", "transactions", "budgets", "goals", "rules")}
        return counts
