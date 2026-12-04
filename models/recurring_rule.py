"""The RecurringRule model (E2): a payment that repeats every month."""
from datetime import date

from models.base import BaseModel
from models.money import MAX_PAISA
from models.month import Month


class RecurringRule(BaseModel):
    """E.g. "Gym fee, Rs 2,500, on day 5 of every month"."""

    def __init__(self, user_id: int, category_id: int | None, amount_paisa: int,
                 description: str, day_of_month: int, start_month: Month,
                 end_month: Month | None = None, last_generated_month: Month | None = None,
                 is_active: bool = True, id: int | None = None,
                 category_name: str | None = None, category_kind: str | None = None):
        self._id = id
        self._user_id = user_id
        self._category_id = category_id
        self._amount_paisa = amount_paisa
        self._description = (description or "").strip()
        self._day_of_month = day_of_month
        self._start_month = start_month
        self._end_month = end_month
        self._last_generated_month = last_generated_month
        self._is_active = bool(is_active)
        self._category_name = category_name
        self._category_kind = category_kind

    @property
    def id(self): return self._id
    @property
    def user_id(self): return self._user_id
    @property
    def category_id(self): return self._category_id
    @property
    def amount_paisa(self): return self._amount_paisa
    @property
    def description(self): return self._description
    @property
    def day_of_month(self): return self._day_of_month
    @property
    def start_month(self): return self._start_month
    @property
    def end_month(self): return self._end_month
    @property
    def last_generated_month(self): return self._last_generated_month
    @property
    def is_active(self): return self._is_active
    @property
    def category_name(self): return self._category_name
    @property
    def category_kind(self): return self._category_kind

    def occurs_in(self, month: Month) -> bool:
        """True if the rule is active in this month."""
        if not self._is_active or month < self._start_month:
            return False
        return self._end_month is None or month <= self._end_month

    def date_in(self, month: Month) -> date:
        """The payment date in a month. Day 31 becomes the 30th in a
        30-day month and the 28th/29th in February (clamped)."""
        return date(month.year, month.month, min(self._day_of_month, month.days))

    def validate(self, today=None) -> dict[str, str]:
        errors = {}
        if not 0 < (self._amount_paisa or 0) <= MAX_PAISA:
            errors["amount"] = "Amount must be more than zero (max Rs 10,000,000)."
        if not 1 <= len(self._description) <= 100:
            errors["description"] = "Description must be 1–100 characters."
        if not isinstance(self._day_of_month, int) or not 1 <= self._day_of_month <= 31:
            errors["day_of_month"] = "Day must be between 1 and 31."
        if self._category_id is None:
            errors["category_id"] = "Choose a category."
        if self._end_month is not None and self._end_month < self._start_month:
            errors["end_month"] = "End month must be after the start month."
        return errors

    @classmethod
    def from_row(cls, row) -> "RecurringRule":
        keys = row.keys()
        return cls(row["user_id"], row["category_id"], row["amount_paisa"], row["description"],
                   row["day_of_month"], Month.from_key(row["start_month"]),
                   Month.from_key(row["end_month"]) if row["end_month"] else None,
                   Month.from_key(row["last_generated_month"]) if row["last_generated_month"] else None,
                   row["is_active"], row["id"],
                   row["category_name"] if "category_name" in keys else None,
                   row["category_kind"] if "category_kind" in keys else None)

    def __repr__(self) -> str:
        return f"RecurringRule({self._description!r}, {self._amount_paisa}, day {self._day_of_month})"
