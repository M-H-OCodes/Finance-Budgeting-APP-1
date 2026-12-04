"""SQL for the savings_goals table."""
from models.savings_goal import SavingsGoal
from repositories.base_repository import BaseRepository


class GoalRepository(BaseRepository):
    """One active goal per user is shown; older ones are kept as history."""

    def active(self, user_id: int) -> SavingsGoal | None:
        row = self._fetch_one(
            """SELECT * FROM savings_goals WHERE user_id = ? AND status = 'active'
               ORDER BY id DESC LIMIT 1""", (user_id,))
        return SavingsGoal.from_row(row) if row else None

    def list_for_user(self, user_id: int) -> list[SavingsGoal]:
        rows = self._fetch_all("SELECT * FROM savings_goals WHERE user_id = ? ORDER BY id", (user_id,))
        return [SavingsGoal.from_row(r) for r in rows]

    def get(self, user_id: int, goal_id: int) -> SavingsGoal | None:
        row = self._fetch_one("SELECT * FROM savings_goals WHERE id = ? AND user_id = ?",
                              (goal_id, user_id))
        return SavingsGoal.from_row(row) if row else None

    def add(self, goal: SavingsGoal) -> int:
        """Save a new active goal; any previous active goal is archived."""
        with self.atomic():
            self._execute("UPDATE savings_goals SET status = 'archived' "
                          "WHERE user_id = ? AND status = 'active'", (goal.user_id,))
            cursor = self._execute(
                """INSERT INTO savings_goals (user_id, name, target_paisa, already_saved_paisa,
                                              start_date, target_date, status)
                   VALUES (?, ?, ?, ?, ?, ?, 'active')""",
                (goal.user_id, goal.name, goal.target_paisa, goal.already_saved_paisa,
                 goal.start_date.isoformat(),
                 goal.target_date.isoformat() if goal.target_date else None))
        return cursor.lastrowid

    def update(self, goal: SavingsGoal) -> None:
        self._execute(
            """UPDATE savings_goals SET name = ?, target_paisa = ?, already_saved_paisa = ?,
                                        target_date = ?, status = ?
               WHERE id = ? AND user_id = ?""",
            (goal.name, goal.target_paisa, goal.already_saved_paisa,
             goal.target_date.isoformat() if goal.target_date else None, goal.status,
             goal.id, goal.user_id))
