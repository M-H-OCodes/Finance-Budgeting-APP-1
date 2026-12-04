"""The SavingsGoal model (SC12): e.g. "Emergency fund, Rs 200,000"."""
from datetime import date

from models.base import BaseModel
from models.money import MAX_PAISA
from models.month import Month

STATUSES = ("active", "achieved", "archived")


class SavingsGoal(BaseModel):
    """A savings goal. target_date is optional: None means "as soon as possible"."""

    def __init__(self, user_id: int, name: str, target_paisa: int, start_date: date,
                 target_date: date | None = None, already_saved_paisa: int = 0,
                 status: str = "active", id: int | None = None):
        self._id = id
        self._user_id = user_id
        self._name = (name or "").strip()
        self._target_paisa = target_paisa
        self._already_saved_paisa = already_saved_paisa
        self._start_date = start_date
        self._target_date = target_date
        self._status = status

    @property
    def id(self): return self._id
    @property
    def user_id(self): return self._user_id
    @property
    def name(self): return self._name
    @property
    def target_paisa(self): return self._target_paisa
    @property
    def already_saved_paisa(self): return self._already_saved_paisa
    @property
    def start_date(self): return self._start_date
    @property
    def target_date(self): return self._target_date
    @property
    def status(self): return self._status

    @property
    def start_month(self) -> Month:
        return Month.from_date(self._start_date)

    @property
    def is_asap(self) -> bool:
        """True when there is no deadline ("as soon as possible")."""
        return self._target_date is None

    def validate(self, today: date | None = None) -> dict[str, str]:
        today = today or date.today()
        errors = {}
        if not 1 <= len(self._name) <= 50:
            errors["name"] = "Name must be 1–50 characters."
        if not 0 < self._target_paisa <= MAX_PAISA:
            errors["target"] = "Goal amount must be more than Rs 0 (max Rs 10,000,000)."
        if not 0 <= self._already_saved_paisa <= MAX_PAISA:
            errors["already_saved"] = "Amount already saved must be Rs 0 or more."
        if self._target_date is not None and self._target_date <= today:
            errors["target_date"] = "Target date must be in the future (or leave it empty)."
        if self._status not in STATUSES:
            errors["status"] = "Unknown status."
        return errors

    @classmethod
    def from_row(cls, row) -> "SavingsGoal":
        return cls(row["user_id"], row["name"], row["target_paisa"],
                   date.fromisoformat(row["start_date"]),
                   date.fromisoformat(row["target_date"]) if row["target_date"] else None,
                   row["already_saved_paisa"], row["status"], row["id"])

    def __repr__(self) -> str:
        return f"SavingsGoal({self._name!r}, target={self._target_paisa}, by={self._target_date})"
