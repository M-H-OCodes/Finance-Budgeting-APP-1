"""Search, filter and sort transactions (SC9), with a hand-written merge sort."""
from dataclasses import dataclass, field
from datetime import date
from typing import Callable

from models.transaction import Transaction

SORT_KEYS: dict[str, Callable[[Transaction], object]] = {
    "date": lambda t: t.txn_date,
    "amount": lambda t: t.amount_paisa,
}


@dataclass
class SearchCriteria:
    """Every filter is optional; filters that are set are combined with AND."""
    category_ids: set[int] = field(default_factory=set)
    date_from: date | None = None
    date_to: date | None = None
    min_paisa: int | None = None
    max_paisa: int | None = None
    keyword: str = ""
    sort_key: str = "date"
    descending: bool = True


class SearchService:
    """Filters a list of transactions, then sorts it with merge sort."""

    @staticmethod
    def matches(t: Transaction, c: SearchCriteria) -> bool:
        """True if t passes EVERY filter that is set (combinable filters)."""
        if c.category_ids and t.category_id not in c.category_ids:
            return False
        if c.date_from and t.txn_date < c.date_from:
            return False
        if c.date_to and t.txn_date > c.date_to:
            return False
        if c.min_paisa is not None and t.amount_paisa < c.min_paisa:
            return False
        if c.max_paisa is not None and t.amount_paisa > c.max_paisa:
            return False
        if c.keyword:
            # Case-insensitive: compare both sides in lower case.
            # casefold() is a stronger lower() that also handles e.g. German ß.
            needle = c.keyword.strip().casefold()
            haystack = f"{t.description} {t.category_name or ''}".casefold()
            if needle not in haystack:
                return False
        return True

    @staticmethod
    def totals(results: list[Transaction]) -> tuple[int, int]:
        """(money in, money out) for a list of results."""
        money_in = sum(t.amount_paisa for t in results if t.is_income)
        return money_in, sum(t.amount_paisa for t in results) - money_in

    def search(self, transactions: list[Transaction], c: SearchCriteria) -> list[Transaction]:
        """Linear filter (O(n)), then merge sort (O(n log n))."""
        found = [t for t in transactions if self.matches(t, c)]
        key = SORT_KEYS.get(c.sort_key, SORT_KEYS["date"])
        return self.merge_sort(found, key, c.descending)

    def merge_sort(self, items: list, key: Callable, descending: bool = False) -> list:
        """Return a NEW sorted list (the input is not changed).

        Pseudocode:
            IF the list has 0 or 1 items: it is already sorted
            split it into a left half and a right half
            sort each half (recursively)
            MERGE the two sorted halves

        Time O(n log n): the list is halved log2(n) times, and each level of
        halving does O(n) work merging. Extra memory O(n) for the new lists.
        """
        if len(items) <= 1:
            return list(items)
        middle = len(items) // 2
        left = self.merge_sort(items[:middle], key, descending)
        right = self.merge_sort(items[middle:], key, descending)
        return self._merge(left, right, key, descending)

    @staticmethod
    def _merge(left: list, right: list, key: Callable, descending: bool) -> list:
        """Merge two sorted lists into one.

        STABLE: when two keys are EQUAL we always take from the LEFT list
        first, so items that tie keep their original order. That matters
        here: the list arrives newest-first, so sorting by amount keeps
        same-amount transactions in date order.
        Note: descending is handled in the comparison, NOT by reversing an
        ascending result, because reversing would flip the order of ties
        and break stability.
        """
        result, i, j = [], 0, 0
        while i < len(left) and j < len(right):
            a, b = key(left[i]), key(right[j])
            take_left = a >= b if descending else a <= b      # ties -> left
            if take_left:
                result.append(left[i])
                i += 1
            else:
                result.append(right[j])
                j += 1
        result.extend(left[i:])     # at most one of these two adds anything
        result.extend(right[j:])
        return result
