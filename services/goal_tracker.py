"""Savings goal progress (SC12)."""
import math
from dataclasses import dataclass
from datetime import date

from models.month import Month
from models.savings_goal import SavingsGoal


@dataclass
class GoalProgress:
    saved: int
    remaining: int
    percent: float
    average_monthly: int | None          # recent saving rate
    required_per_month: int | None       # only when there is a target date
    months_left: int | None
    projected_completion: Month | None   # None = not reachable at the current rate
    on_track: bool | None
    achieved: bool


class GoalTracker:
    """How far along a goal is and when it will be reached."""

    @staticmethod
    def months_between(a: Month, b: Month) -> int:
        """Whole months from a to b (Dec 2026 -> Mar 2027 = 3)."""
        return (b.year - a.year) * 12 + (b.month - a.month)

    @staticmethod
    def add_months(m: Month, n: int) -> Month:
        index = m.year * 12 + (m.month - 1) + n
        return Month(index // 12, index % 12 + 1)

    @staticmethod
    def net_by_month(rows) -> dict[Month, int]:
        """Income minus expenses per month, from (month, kind, total) rows."""
        nets: dict[Month, int] = {}
        for row in rows:
            m = Month.from_key(row["month"])
            sign = 1 if row["kind"] == "income" else -1
            nets[m] = nets.get(m, 0) + sign * row["total_paisa"]
        return nets

    def saved_so_far(self, goal: SavingsGoal, nets: dict[Month, int], current: Month) -> int:
        """Money already put aside + what was left over in every FINISHED
        month since the goal started. A month where you spent more than
        you earned reduces it. The current month is not counted until it ends."""
        total = goal.already_saved_paisa
        for month, net in nets.items():
            if goal.start_month <= month < current:
                total += net
        return max(total, 0)

    def progress(self, goal: SavingsGoal, nets: dict[Month, int], today: date,
                 fallback_monthly: int | None = None) -> GoalProgress:
        """Full progress report.

        Pseudocode:
            saved      <- already saved + net of each finished month since start
            remaining  <- target - saved
            average    <- mean net of the last 3 finished months
                          (or this month's forecast if there is no history)
            IF target date:  required per month <- remaining / months left
            months needed <- ceiling(remaining / average)
            completion <- this month + months needed - 1
        """
        current = Month.from_date(today)
        saved = self.saved_so_far(goal, nets, current)
        remaining = max(goal.target_paisa - saved, 0)
        percent = min(saved * 100 / goal.target_paisa, 100.0)
        achieved = remaining == 0

        finished = sorted(m for m in nets if goal.start_month <= m < current)[-3:]
        if finished:
            # Whole rupees: it is an average, paisa would be false precision.
            average = round(sum(nets[m] for m in finished) / len(finished) / 100) * 100
        else:
            average = fallback_monthly

        required = months_left = None
        if goal.target_date and not achieved:
            months_left = max(self.months_between(current, Month.from_date(goal.target_date)) + 1, 1)
            required = math.ceil(remaining / months_left)

        completion = None
        if achieved:
            completion = current
        elif average and average > 0:
            completion = self.add_months(current, math.ceil(remaining / average) - 1)

        on_track = None
        if required is not None and average is not None:
            on_track = average >= required
        return GoalProgress(saved, remaining, percent, average, required, months_left,
                            completion, on_track, achieved)
