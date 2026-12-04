"""Budget threshold alerts (SC6), escalating from quiet to loud."""
from dataclasses import dataclass, field

from models.alert import LEVEL_BY_THRESHOLD, Alert
from services.budget_calculator import BudgetCalculator

LEVEL_ORDER = {"none": 0, "info": 1, "warning": 2, "critical": 3}


@dataclass
class ImpactPreview:
    """What adding one more expense would do, shown BEFORE it is saved."""
    percent_before: float | None
    percent_after: float | None
    new_thresholds: list[int] = field(default_factory=list)
    level: str = "none"                # loudest level that would newly fire
    remaining_after: int | None = None

    @property
    def goes_over(self) -> bool:
        """True if this expense would take the category to 100% or more."""
        return 100 in self.new_thresholds


class AlertEngine:
    """Decides which alerts to create when spending changes.

    Thresholds are 25, 50, 75 and 100 %. 25 and 50 are "info" (badge only),
    75 is "warning" (amber banner + notification) and 100 is "critical"
    (red banner on every page until acknowledged + notification).
    """

    def __init__(self, thresholds: tuple[int, ...] = (25, 50, 75, 100)):
        self._thresholds = tuple(sorted(thresholds))
        self._calculator = BudgetCalculator()

    @staticmethod
    def level_for(threshold: int) -> str:
        return LEVEL_BY_THRESHOLD[threshold]

    def crossed(self, percent: float | None, fixed: bool = False) -> list[int]:
        """All thresholds at or below `percent`, lowest first.

        Fixed costs (rent, gym fee) are different: paying them in full is
        normal, so the only alert is when the cost goes UP, i.e. strictly
        more than 100% of the usual amount.
        """
        if percent is None:
            return []
        if fixed:
            return [100] if percent > 100 else []
        return [t for t in self._thresholds if percent >= t]

    def check(self, user_id: int, month_key: str, limits: dict[int, int],
              spend: dict[int, int], already_fired: set[tuple[int, int]],
              names: dict[int, str] | None = None,
              fixed: dict[int, int] | None = None) -> list[Alert]:
        """Return the NEW alerts for this month.

        `names` maps category_id -> name so messages can say "Food".
        `fixed` maps each FIXED category to its usual monthly amount. For
        those, the budget limit (or, if none, the usual amount) is the
        reference, and only an increase above it raises an alert.

        Pseudocode:
            new_alerts <- empty list
            FOR each (category, limit) in limits:
                percent <- spent[category] / limit x 100
                fresh   <- thresholds crossed by percent
                           that are NOT already in already_fired
                IF fresh is empty: continue
                FOR each threshold t in fresh:
                    create alert(category, t)
                    mark it read UNLESS t is the highest in fresh
                add them to new_alerts
            RETURN new_alerts

        Why mark the lower ones read? If one big expense jumps a category
        from 10% to 80%, the 25, 50 and 75 alerts are all recorded (so they
        can never fire later), but only the 75% one is shown. Three
        notifications at once would be noise, and noise gets ignored.
        """
        fixed = fixed or {}
        references = dict(limits)
        for category_id, usual in fixed.items():
            if category_id not in references and usual > 0:
                references[category_id] = usual   # no limit set: use the usual amount

        new_alerts = []
        for category_id, limit in references.items():
            spent = spend.get(category_id, 0)
            is_fixed = category_id in fixed
            percent = self._calculator.percent_used(spent, limit)
            fresh = [t for t in self.crossed(percent, is_fixed)
                     if (category_id, t) not in already_fired]
            if not fresh:
                continue
            highest = fresh[-1]
            for threshold in fresh:
                new_alerts.append(Alert(user_id, category_id, month_key, threshold,
                                        spent, limit, is_read=threshold != highest,
                                        category_name=(names or {}).get(category_id),
                                        is_fixed=is_fixed))
        return new_alerts

    def preview(self, spent: int, limit: int | None, extra: int,
                fixed: bool = False) -> ImpactPreview:
        """What would happen if `extra` paisa were added to this category.

        Used by the transaction form to warn the user before saving, so a
        big purchase that blows the budget is a conscious choice.
        """
        before = self._calculator.percent_used(spent, limit)
        after = self._calculator.projected_percent(spent, limit, extra)
        already = set(self.crossed(before, fixed))
        new = [t for t in self.crossed(after, fixed) if t not in already]
        level = self.level_for(new[-1]) if new else "none"
        remaining = None if limit is None else limit - spent - extra
        return ImpactPreview(before, after, new, level, remaining)
