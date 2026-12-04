"""End-of-month savings forecast (SC7): two methods, compared by backtesting.

Design: the Strategy pattern. Both methods inherit from ForecastMethod and
share one interface (predict). SpendingForecaster can run either, compare
them on past months, and pick the more accurate one without any
"if method == ..." branching.
"""
import math
import statistics
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

# Below this many days, an average is too noisy to trust (e.g. on day 1
# a single Rs 8,000 rent payment would predict Rs 240,000 of spending).
MIN_DAYS = 3


@dataclass
class MonthSnapshot:
    """Everything a forecast needs, as plain numbers (no database, no Flask).

    daily_total[i]    = all expenses on day i+1 (only days so far)
    daily_variable[i] = the same WITHOUT fixed costs (rent, gym fee...)
    known_upcoming    = fixed/recurring payments still to come this month
    previous_tail     = variable spending on the last 7 days of LAST month,
                        so a 7-day window still has 7 days early in a month
    """
    days_in_month: int
    day: int                        # days elapsed, including today
    daily_total: list[int]
    daily_variable: list[int]
    known_upcoming: int = 0
    expected_income: int = 0
    budget_total: int | None = None
    previous_tail: list[int] = field(default_factory=list)

    @property
    def spent_so_far(self) -> int:
        return sum(self.daily_total)

    @property
    def days_left(self) -> int:
        """Days AFTER today."""
        return self.days_in_month - self.day


@dataclass
class ForecastResult:
    """One method's prediction for the end of the month."""
    method: str                     # "linear", "wma" or "budget"
    label: str
    predicted_spend: int
    predicted_savings: int
    low_savings: int                # pessimistic end of the range
    high_savings: int               # optimistic end of the range
    enough_data: bool
    note: str = ""


class ForecastMethod(ABC):
    """Common skeleton for every forecasting method (template method).

    predict() handles the cases every method shares (too little data,
    building the range); subclasses only supply _estimate().
    """
    name = "abstract"
    label = "Abstract"

    def predict(self, s: MonthSnapshot) -> ForecastResult:
        if not self._enough_data(s):
            return self._fallback(s)
        spend, spread = self._estimate(s)
        return self._result(s, spend, spread)

    def _enough_data(self, s: MonthSnapshot) -> bool:
        """Hook: can this method make a sensible estimate yet?"""
        return s.day >= MIN_DAYS and s.spent_so_far > 0

    @staticmethod
    def _whole_rupees(paisa: float) -> int:
        """Forecasts are estimates, so paisa would be false precision."""
        return round(paisa / 100) * 100

    @abstractmethod
    def _estimate(self, s: MonthSnapshot) -> tuple[int, int]:
        """Return (predicted total spend for the month, uncertainty spread)."""

    @staticmethod
    def _spread(values: list[int], days_left: int) -> int:
        """How far the remaining days could plausibly add up differently.

        If each future day varies like the past days did (standard
        deviation sd), the total of n independent days varies by about
        sd x sqrt(n). That gives a range of roughly 2 in 3 likely outcomes.
        """
        if len(values) < 2 or days_left == 0:
            return 0
        return ForecastMethod._whole_rupees(statistics.pstdev(values) * math.sqrt(days_left))

    def _result(self, s: MonthSnapshot, spend: int, spread: int,
                enough: bool = True, note: str = "") -> ForecastResult:
        spend = self._whole_rupees(spend)
        floor = s.spent_so_far + s.known_upcoming   # can't spend less than this
        low_spend = self._whole_rupees(max(spend - spread, floor))
        high_spend = max(spend + spread, low_spend)
        return ForecastResult(self.name, self.label, spend, s.expected_income - spend,
                              s.expected_income - high_spend, s.expected_income - low_spend,
                              enough, note)

    def _fallback(self, s: MonthSnapshot) -> ForecastResult:
        """Day 1-2, or nothing recorded yet: assume the budget will be spent.

        With no budget either, the best honest guess is what is already
        spent plus the payments we know are coming."""
        known = s.spent_so_far + s.known_upcoming
        if s.budget_total:
            spend = max(s.budget_total, known)
            note = "Not enough spending recorded yet, so this assumes you spend your whole budget."
        else:
            spend = known
            note = "Not enough spending recorded yet. Set a budget for a better early estimate."
        result = self._result(s, spend, 0, enough=False, note=note)
        result.method, result.label = "budget", "Budget-based estimate"
        result.low_savings = s.expected_income - spend
        result.high_savings = s.expected_income - known
        return result


class LinearForecast(ForecastMethod):
    """(a) Average daily spend so far x days left.

    Pseudocode:
        average <- spent_so_far / days_elapsed
        predicted <- spent_so_far + average x days_left
    Simple, but a big one-off payment early in the month (rent on day 1)
    inflates the average for every remaining day.
    """
    name = "linear"
    label = "Linear (average so far)"

    def _estimate(self, s: MonthSnapshot) -> tuple[int, int]:
        average = s.spent_so_far / s.day
        spend = s.spent_so_far + self._whole_rupees(average * s.days_left)
        return spend, self._spread(s.daily_total, s.days_left)


class WeightedMovingAverageForecast(ForecastMethod):
    """(b) Weighted moving average of the last 7 days + known payments.

    Pseudocode:
        recent <- last 7 days of VARIABLE spending (fixed costs removed)
        weights <- 1, 2, ..., 7   (yesterday counts 7x as much as a week ago)
        wma <- SUM(weight x amount) / SUM(weights)
        predicted <- spent_so_far + wma x days_left + known_upcoming
    Reacts quickly when habits change, and is not fooled by rent.
    """
    name = "wma"
    label = "Weighted 7-day average + known payments"

    def __init__(self, window: int = 7):
        self._window = window

    def weighted_average(self, values: list[int]) -> float:
        """Most recent value has the biggest weight."""
        recent = values[-self._window:]
        weights = range(1, len(recent) + 1)
        return sum(w * v for w, v in zip(weights, recent)) / sum(weights)

    def _series(self, s: MonthSnapshot) -> list[int]:
        """The last 7 days, reaching back into last month when needed
        (on the 3rd: Nov 27-30 + Dec 1-3). A true MOVING window."""
        return (s.previous_tail + s.daily_variable)[-self._window:]

    def _enough_data(self, s: MonthSnapshot) -> bool:
        series = self._series(s)
        return len(series) >= MIN_DAYS and sum(series) > 0

    def _estimate(self, s: MonthSnapshot) -> tuple[int, int]:
        series = self._series(s)
        wma = self.weighted_average(series)
        spend = s.spent_so_far + self._whole_rupees(wma * s.days_left) + s.known_upcoming
        return spend, self._spread(series, s.days_left)


class SpendingForecaster:
    """Runs every method, measures which one has been more accurate, and
    recommends it."""

    DEFAULT = "wma"     # used when there is no history to test against yet

    def __init__(self, methods: list[ForecastMethod] | None = None):
        self._methods = methods or [LinearForecast(), WeightedMovingAverageForecast()]

    def forecast_all(self, s: MonthSnapshot) -> list[ForecastResult]:
        return [m.predict(s) for m in self._methods]

    @staticmethod
    def snapshot_at(daily_total: list[int], daily_variable: list[int], cutoff: int) -> MonthSnapshot:
        """Pretend we are on day `cutoff` of a FINISHED month: keep only the
        first `cutoff` days. Fixed costs that came later count as "known
        upcoming", because rent and fees are known in advance."""
        fixed_total = sum(daily_total) - sum(daily_variable)
        fixed_so_far = sum(daily_total[:cutoff]) - sum(daily_variable[:cutoff])
        return MonthSnapshot(len(daily_total), cutoff, daily_total[:cutoff],
                             daily_variable[:cutoff], fixed_total - fixed_so_far)

    def backtest(self, past_months: list[tuple[list[int], list[int]]]) -> dict[str, int]:
        """Mean absolute error (in paisa) of each method on past months.

        Pseudocode:
            FOR each finished month:
                snapshot <- the month as it looked on its middle day
                actual   <- what was really spent in the whole month
                FOR each method: error <- |prediction - actual|
            RETURN average error per method   (lower = more accurate)
        """
        errors: dict[str, list[int]] = {m.name: [] for m in self._methods}
        for daily_total, daily_variable in past_months:
            if sum(daily_total) == 0:
                continue                       # an empty month tells us nothing
            snapshot = self.snapshot_at(daily_total, daily_variable, len(daily_total) // 2)
            actual = sum(daily_total)
            for method in self._methods:
                result = method.predict(snapshot)
                errors[method.name].append(abs(result.predicted_spend - actual))
        return {name: ForecastMethod._whole_rupees(sum(e) / len(e))
                for name, e in errors.items() if e}

    def choose(self, results: list[ForecastResult], errors: dict[str, int]) -> ForecastResult:
        """The method with the smallest past error (or the default)."""
        best = min(errors, key=errors.get) if errors else self.DEFAULT
        for result in results:
            if result.method == best:
                return result
        return results[0]        # all methods fell back to the budget estimate
