"""Savings suggestions (SC11): a greedy, proportional cut allocation.

If the forecast misses the savings target, work out how much needs cutting
and share that cut between the categories that CAN be cut: flexible ones
first, essential ones only if that is not enough, fixed costs never. No
category is cut below its floor (the "least I could manage on" answer).
"""
import math
from dataclasses import dataclass, field

from models.money import Money

UNIT = 1000          # cuts are worked out in steps of Rs 10, so tips are readable


@dataclass
class CutCandidate:
    """A category that might be cut, with this month's numbers."""
    category_id: int
    name: str
    spending_type: str          # "flexible" or "essential" ("fixed" is skipped)
    spent_so_far: int
    projected: int              # expected total spend this month at the current rate
    floor: int = 0              # never cut below this
    limit: int | None = None    # budget limit, if any

    @property
    def room(self) -> int:
        """How much could still be saved: you can't un-spend money already
        spent, and you can't go below the floor."""
        return max(self.projected - max(self.floor, self.spent_so_far), 0)

    @property
    def weight(self) -> int:
        """Share of the cut it should take: its size, plus its overspend
        counted again, so categories already over budget take more."""
        over = max(self.projected - self.limit, 0) if self.limit is not None else 0
        return self.projected + over


@dataclass
class Suggestion:
    category_id: int
    name: str
    cut_paisa: int
    per_day_paisa: int
    message: str


@dataclass
class SuggestionPlan:
    shortfall: int
    suggestions: list[Suggestion] = field(default_factory=list)
    uncovered: int = 0          # what even the cuts cannot cover

    @property
    def reachable(self) -> bool:
        return self.uncovered == 0


class SuggestionEngine:
    """Builds the plain-language cut suggestions."""

    @staticmethod
    def project(spent: int, day: int, days_in_month: int,
                tail: int = 0, tail_days: int = 0) -> int:
        """A category's expected month total if it keeps its daily rate.

        Early in the month a few days are a poor guide, so the rate can
        include the last `tail_days` of last month (`tail` = spent then):
            rate <- (spent + tail) / (day + tail_days)
        """
        if day + tail_days <= 0:
            return spent
        rate = (spent + tail) / (day + tail_days)
        return spent + round(rate * (days_in_month - day))

    @staticmethod
    def largest_remainder(total: int, weights: dict[int, int]) -> dict[int, int]:
        """Split `total` whole units in proportion to `weights` so the parts
        add up EXACTLY to total.

        Pseudocode:
            exact share_i <- total x weight_i / sum(weights)
            give each item the whole-number part of its share
            hand the units left over to the largest fractional parts
        """
        weight_sum = sum(weights.values())
        exact = {k: total * w / weight_sum for k, w in weights.items()}
        shares = {k: math.floor(v) for k, v in exact.items()}
        leftover = total - sum(shares.values())
        for k in sorted(exact, key=lambda k: exact[k] - shares[k], reverse=True)[:leftover]:
            shares[k] += 1
        return shares

    def _allocate(self, units: int, pool: list[CutCandidate], cuts: dict[int, int]) -> int:
        """Greedy proportional allocation with caps ("water filling").

        Pseudocode:
            WHILE units still needed AND pool not empty:
                share <- units split in proportion to weights
                capped <- categories whose share >= the room they have left
                IF nobody is capped:
                    give every category its share; RETURN 0
                give each capped category ALL its room, remove it from the pool,
                and share what is still needed among the rest (loop again)
            RETURN units still needed
        Each loop removes at least one category, so it ends after at most
        len(pool) rounds.
        """
        room_left = {c.category_id: c.room // UNIT for c in pool}
        active = [c for c in pool if room_left[c.category_id] > 0]
        while units > 0 and active:
            shares = self.largest_remainder(units, {c.category_id: c.weight for c in active})
            capped = [c for c in active if shares[c.category_id] >= room_left[c.category_id]]
            if not capped:
                for c in active:
                    cuts[c.category_id] = cuts.get(c.category_id, 0) + shares[c.category_id]
                return 0
            for c in capped:
                take = room_left[c.category_id]
                cuts[c.category_id] = cuts.get(c.category_id, 0) + take
                units -= take
                active.remove(c)
        return units

    def plan(self, shortfall: int, candidates: list[CutCandidate], days_left: int) -> SuggestionPlan:
        """Cuts that close `shortfall` (paisa), flexible categories first."""
        if shortfall <= 0:
            return SuggestionPlan(0)
        units = math.ceil(shortfall / UNIT)
        cuts: dict[int, int] = {}
        for tier in ("flexible", "essential"):          # fixed costs are never cut
            pool = [c for c in candidates if c.spending_type == tier]
            units = self._allocate(units, pool, cuts)
            if units == 0:
                break

        by_id = {c.category_id: c for c in candidates}
        suggestions = []
        for category_id, cut_units in sorted(cuts.items(), key=lambda kv: kv[1], reverse=True):
            if cut_units == 0:
                continue
            cut = cut_units * UNIT
            # "About Rs 80/day": rounded to whole rupees on purpose.
            per_day = round(cut / days_left / 100) * 100 if days_left > 0 else cut
            name = by_id[category_id].name
            message = (f"Cut {name} by {Money.format(cut)}"
                       + (f" (about {Money.format(per_day)}/day)" if days_left > 1 else "")
                       + " to reach your goal.")
            suggestions.append(Suggestion(category_id, name, cut, per_day, message))
        return SuggestionPlan(shortfall, suggestions, units * UNIT if units > 0 else 0)
