"""The Budget model: one month's total limit plus per-category limits."""
from models.base import BaseModel
from models.money import MAX_PAISA
from models.month import Month


class Budget(BaseModel):
    """A monthly budget (SC3).

    category_limits maps category_id -> limit in paisa. Categories without a
    limit are simply missing from the dict.
    """

    def __init__(self, user_id: int, month: Month, total_limit_paisa: int,
                 savings_target_paisa: int = 0,
                 category_limits: dict[int, int] | None = None, id: int | None = None):
        self._id = id
        self._user_id = user_id
        self._month = month
        self._total_limit_paisa = total_limit_paisa
        self._savings_target_paisa = savings_target_paisa
        self._category_limits = dict(category_limits or {})

    @property
    def id(self): return self._id
    @property
    def user_id(self): return self._user_id
    @property
    def month(self) -> Month: return self._month
    @property
    def total_limit_paisa(self): return self._total_limit_paisa
    @property
    def savings_target_paisa(self): return self._savings_target_paisa

    @property
    def category_limits(self) -> dict[int, int]:
        """A COPY of the limits, so code outside the class cannot change them
        by accident (encapsulation)."""
        return dict(self._category_limits)

    def limit_for(self, category_id: int) -> int | None:
        """The limit for one category, or None if it has no limit."""
        return self._category_limits.get(category_id)

    def limits_total(self) -> int:
        """Sum of all per-category limits."""
        return sum(self._category_limits.values())

    def limits_exceed_total(self) -> bool:
        """True when category limits add up to more than the total (SC3 warning)."""
        return self.limits_total() > self._total_limit_paisa

    def unallocated_paisa(self) -> int:
        """Money in the total not yet given to any category (negative if over)."""
        return self._total_limit_paisa - self.limits_total()

    def copy_for(self, month: Month) -> "Budget":
        """Same numbers for another month, used by "Copy last month" (SC3)."""
        return Budget(self._user_id, month, self._total_limit_paisa,
                      self._savings_target_paisa, self._category_limits)

    def validate(self, today=None) -> dict[str, str]:
        errors = {}
        if not 0 < self._total_limit_paisa <= MAX_PAISA:
            errors["total_limit"] = "Total budget must be more than Rs 0."
        if not 0 <= self._savings_target_paisa <= MAX_PAISA:
            errors["savings_target"] = "Savings target must be Rs 0 or more."
        for category_id, limit in self._category_limits.items():
            if not 0 <= limit <= MAX_PAISA:
                errors[f"limit_{category_id}"] = "Limit must be Rs 0 or more."
        return errors

    def __repr__(self) -> str:
        return (f"Budget({self._month.key}, total={self._total_limit_paisa}, "
                f"limits={len(self._category_limits)})")
