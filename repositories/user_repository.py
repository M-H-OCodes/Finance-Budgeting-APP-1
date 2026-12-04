"""SQL for the users table."""
from models.user import User
from repositories.base_repository import BaseRepository


class UserRepository(BaseRepository):
    """Create, find and update user accounts."""

    def add(self, user: User) -> int:
        """Insert a new user and return its id."""
        cursor = self._execute(
            """INSERT INTO users (username, password_hash, monthly_income_paisa,
                                  savings_target_paisa, theme, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user.username, user.password_hash, user.monthly_income_paisa,
             user.savings_target_paisa, user.theme, self._now()),
        )
        return cursor.lastrowid

    def get(self, user_id: int) -> User | None:
        row = self._fetch_one("SELECT * FROM users WHERE id = ?", (user_id,))
        return User.from_row(row) if row else None

    def get_by_username(self, username: str) -> User | None:
        """Case-insensitive because the column is COLLATE NOCASE."""
        row = self._fetch_one("SELECT * FROM users WHERE username = ?", (username.strip(),))
        return User.from_row(row) if row else None

    def username_taken(self, username: str) -> bool:
        return self.get_by_username(username) is not None

    def update_settings(self, user: User) -> None:
        """Save the editable settings: income, savings target and theme."""
        self._execute(
            """UPDATE users SET monthly_income_paisa = ?, savings_target_paisa = ?, theme = ?
               WHERE id = ?""",
            (user.monthly_income_paisa, user.savings_target_paisa, user.theme, user.id),
        )

    def delete(self, user_id: int) -> None:
        """Delete an account and (through ON DELETE CASCADE) all its data."""
        self._execute("DELETE FROM users WHERE id = ?", (user_id,))
