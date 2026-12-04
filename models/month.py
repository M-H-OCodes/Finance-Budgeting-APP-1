"""A calendar month as a small immutable value object."""
import calendar
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, order=True)
class Month:
    """One calendar month, e.g. Month(2026, 12).

    frozen=True makes it immutable (safe to use as a dict key), and
    order=True lets months be compared with < and > (year first, then month).
    """

    year: int
    month: int

    def __post_init__(self):
        if not 1 <= self.month <= 12:
            raise ValueError("Month must be between 1 and 12.")
        if not 2000 <= self.year <= 2100:
            raise ValueError("Year must be between 2000 and 2100.")

    @classmethod
    def from_key(cls, key: str) -> "Month":
        """Parse "YYYY-MM". Raises ValueError for anything else."""
        try:
            year_text, month_text = key.split("-")
            if len(year_text) != 4 or len(month_text) != 2:
                raise ValueError
            return cls(int(year_text), int(month_text))
        except (ValueError, AttributeError):
            raise ValueError("Month must look like 2026-12.") from None

    @classmethod
    def from_date(cls, d: date) -> "Month":
        """The month that contains date d."""
        return cls(d.year, d.month)

    @property
    def key(self) -> str:
        """Storage form, "2026-12"."""
        return f"{self.year:04d}-{self.month:02d}"

    @property
    def days(self) -> int:
        """Number of days in this month (handles leap years)."""
        return calendar.monthrange(self.year, self.month)[1]

    @property
    def first_day(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def last_day(self) -> date:
        return date(self.year, self.month, self.days)

    @property
    def label(self) -> str:
        """Display form, "December 2026"."""
        return f"{calendar.month_name[self.month]} {self.year}"

    def previous(self) -> "Month":
        if self.month == 1:
            return Month(self.year - 1, 12)
        return Month(self.year, self.month - 1)

    def next(self) -> "Month":
        if self.month == 12:
            return Month(self.year + 1, 1)
        return Month(self.year, self.month + 1)

    def contains(self, d: date) -> bool:
        return d.year == self.year and d.month == self.month

    def days_left(self, today: date) -> int:
        """Days left INCLUDING today. Past month -> 0, future month -> all days."""
        if today < self.first_day:
            return self.days
        if today > self.last_day:
            return 0
        return self.days - today.day + 1
