"""Tests for services/search_service.py (SC9)."""
import random
from datetime import date

from models.transaction import Transaction
from services.search_service import SearchCriteria, SearchService

svc = SearchService()


def t(id, amount, d, desc, cat=1, name="Food"):
    return Transaction(1, cat, amount, d, desc, id=id, category_name=name, category_kind="expense")


DATA = [
    t(1, 45_000, date(2026, 12, 3), "Biryani at canteen"),
    t(2, 180_000, date(2026, 12, 2), "Petrol", 2, "Transport/Fuel"),
    t(3, 45_000, date(2026, 12, 1), "Mess bill"),
    t(4, 260_000, date(2026, 11, 28), "Cinema with friends", 3, "Entertainment"),
]


def ids(items):
    return [x.id for x in items]


def test_no_filters_returns_everything_newest_first():
    assert ids(svc.search(DATA, SearchCriteria())) == [1, 2, 3, 4]


def test_keyword_is_case_insensitive_and_checks_category_names():
    assert ids(svc.search(DATA, SearchCriteria(keyword="BIRYANI"))) == [1]
    assert ids(svc.search(DATA, SearchCriteria(keyword="fuel"))) == [2]


def test_filters_combine_with_and():
    c = SearchCriteria(category_ids={1}, min_paisa=40_000, max_paisa=50_000,
                       date_from=date(2026, 12, 2))
    assert ids(svc.search(DATA, c)) == [1]


def test_amount_and_date_ranges_are_inclusive():
    assert ids(svc.search(DATA, SearchCriteria(min_paisa=180_000, max_paisa=260_000))) == [2, 4]
    c = SearchCriteria(date_from=date(2026, 12, 1), date_to=date(2026, 12, 2))
    assert ids(svc.search(DATA, c)) == [2, 3]


def test_no_match():
    assert svc.search(DATA, SearchCriteria(keyword="pizza")) == []


def test_sort_by_amount_ascending_is_stable():
    # 1 and 3 are both Rs 450: they must stay in their original order (1 before 3).
    result = svc.search(DATA, SearchCriteria(sort_key="amount", descending=False))
    assert ids(result) == [1, 3, 2, 4]


def test_sort_by_amount_descending_is_also_stable():
    result = svc.search(DATA, SearchCriteria(sort_key="amount", descending=True))
    assert ids(result) == [4, 2, 1, 3]


def test_merge_sort_matches_python_sorted_on_random_data():
    rng = random.Random(42)
    for size in (0, 1, 2, 7, 100, 501):
        items = [(rng.randint(0, 20), i) for i in range(size)]
        # Python's sorted() is also stable, so even the order of ties must match.
        assert svc.merge_sort(items, key=lambda x: x[0]) == sorted(items, key=lambda x: x[0])
        assert (svc.merge_sort(items, key=lambda x: x[0], descending=True)
                == sorted(items, key=lambda x: -x[0]))


def test_merge_sort_does_not_change_the_input():
    items = [3, 1, 2]
    svc.merge_sort(items, key=lambda x: x)
    assert items == [3, 1, 2]
