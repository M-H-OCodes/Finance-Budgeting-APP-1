"""The User model: one account, with its own stipend and savings target."""
import re

from werkzeug.security import check_password_hash, generate_password_hash

from models.base import BaseModel
from models.money import MAX_PAISA, Money

USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_.]{3,30}")
THEMES = ("system", "light", "dark")


class User(BaseModel):
    """A registered user.

    Ethics: every user's money data is private. Passwords are stored only as
    a salted one-way hash, so even someone who copies the database file
    cannot read anyone's password.
    """

    def __init__(self, username: str, password_hash: str = "",
                 monthly_income_paisa: int = 0, savings_target_paisa: int = 0,
                 theme: str = "system", id: int | None = None,
                 created_at: str | None = None):
        self._id = id
        self._username = (username or "").strip()
        self._password_hash = password_hash
        self._monthly_income_paisa = monthly_income_paisa
        self._savings_target_paisa = savings_target_paisa
        self._theme = theme
        self._created_at = created_at

    # ---- read-only access (encapsulation) ---------------------------------
    @property
    def id(self): return self._id
    @property
    def username(self): return self._username
    @property
    def password_hash(self): return self._password_hash
    @property
    def monthly_income_paisa(self): return self._monthly_income_paisa
    @property
    def savings_target_paisa(self): return self._savings_target_paisa
    @property
    def theme(self): return self._theme
    @property
    def created_at(self): return self._created_at

    # ---- passwords --------------------------------------------------------
    @staticmethod
    def password_problem(plain: str) -> str | None:
        """Return why a new password is too weak, or None if it is fine."""
        if plain is None or len(plain) < 8:
            return "Use at least 8 characters."
        if len(plain) > 128:
            return "Use at most 128 characters."
        if not re.search(r"[A-Za-z]", plain) or not re.search(r"\d", plain):
            return "Use at least one letter and one number."
        return None

    def set_password(self, plain: str) -> None:
        """Hash and store a new password (the plain text is never kept)."""
        self._password_hash = generate_password_hash(plain)

    def check_password(self, plain: str) -> bool:
        """True if `plain` matches the stored hash."""
        return bool(self._password_hash) and check_password_hash(self._password_hash, plain)

    # ---- validation -------------------------------------------------------
    def validate(self, today=None) -> dict[str, str]:
        errors = {}
        if not USERNAME_PATTERN.fullmatch(self._username):
            errors["username"] = "3–30 characters: letters, numbers, _ or . only."
        if not 0 < self._monthly_income_paisa <= MAX_PAISA:
            errors["monthly_income"] = "Enter your monthly stipend or income (more than Rs 0)."
        if self._savings_target_paisa < 0:
            errors["savings_target"] = "Savings target cannot be negative."
        elif self._savings_target_paisa > self._monthly_income_paisa > 0:
            errors["savings_target"] = (
                f"Savings target cannot be more than your income "
                f"({Money.format(self._monthly_income_paisa)})."
            )
        if self._theme not in THEMES:
            errors["theme"] = "Choose system, light or dark."
        return errors

    @classmethod
    def from_row(cls, row) -> "User":
        """Build a User from a database row."""
        return cls(row["username"], row["password_hash"], row["monthly_income_paisa"],
                   row["savings_target_paisa"], row["theme"], row["id"], row["created_at"])

    def __repr__(self) -> str:
        # The hash is deliberately left out so it never ends up in a log.
        return f"User(id={self._id!r}, username={self._username!r})"
