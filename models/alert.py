"""The Alert model: a category crossed 25/50/75/100 % of its limit."""
from models.money import Money

# Escalation agreed with the client: quiet at 25 and 50 %, louder from 75 %.
LEVEL_BY_THRESHOLD = {25: "info", 50: "info", 75: "warning", 100: "critical"}


class Alert:
    """One threshold crossing for one category in one month."""

    def __init__(self, user_id: int, category_id: int, month: str, threshold: int,
                 spent_paisa: int, limit_paisa: int, is_read: bool = False,
                 created_at: str | None = None, id: int | None = None,
                 category_name: str | None = None, category_icon: str | None = None,
                 is_fixed: bool = False):
        if threshold not in LEVEL_BY_THRESHOLD:
            raise ValueError("Threshold must be 25, 50, 75 or 100.")
        self._id = id
        self._user_id = user_id
        self._category_id = category_id
        self._month = month
        self._threshold = threshold
        self._spent_paisa = spent_paisa
        self._limit_paisa = limit_paisa
        self._is_read = bool(is_read)
        self._created_at = created_at
        self._category_name = category_name or "This category"
        self._category_icon = category_icon
        self._is_fixed = bool(is_fixed)     # a fixed cost (rent, gym fee) went up

    @property
    def id(self): return self._id
    @property
    def user_id(self): return self._user_id
    @property
    def category_id(self): return self._category_id
    @property
    def month(self): return self._month
    @property
    def threshold(self): return self._threshold
    @property
    def spent_paisa(self): return self._spent_paisa
    @property
    def limit_paisa(self): return self._limit_paisa
    @property
    def is_read(self): return self._is_read
    @property
    def created_at(self): return self._created_at
    @property
    def category_name(self): return self._category_name
    @property
    def category_icon(self): return self._category_icon

    @property
    def is_fixed(self): return self._is_fixed

    @property
    def level(self) -> str:
        """"info", "warning" or "critical"."""
        return LEVEL_BY_THRESHOLD[self._threshold]

    def mark_read(self) -> None:
        self._is_read = True

    def title(self) -> str:
        """Short heading for banners and notifications."""
        if self._is_fixed:
            return f"{self._category_name} cost went up"
        if self._threshold == 100:
            return f"{self._category_name} budget used up"
        if self._threshold == 75:
            return f"{self._category_name} is at 75%"
        return f"{self._category_name}: {self._threshold}% used"

    def message(self) -> str:
        """Plain-language explanation, more urgent as the level rises."""
        spent = Money.format(self._spent_paisa)
        limit = Money.format(self._limit_paisa)
        left = self._limit_paisa - self._spent_paisa
        if self._is_fixed:
            return (f"You paid {spent} this month; it is usually {limit} "
                    f"({Money.format(-left)} more). Check whether the price has changed.")
        if self._threshold == 100:
            if left < 0:
                return (f"You have spent {spent} of {limit}: {Money.format(-left)} over. "
                        f"That money comes out of your savings.")
            return (f"You have used all {limit} of this budget. "
                    f"Anything more comes out of your savings.")
        if self._threshold == 75:
            return (f"Careful: only {Money.format(left)} left of {limit} "
                    f"for the rest of the month.")
        return f"{spent} spent of {limit}. {Money.format(left)} left."

    def __repr__(self) -> str:
        return f"Alert({self._category_name!r}, {self._threshold}%, {self._month})"
