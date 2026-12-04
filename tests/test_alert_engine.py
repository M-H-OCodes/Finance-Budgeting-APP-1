"""Tests for services/alert_engine.py (SC6)."""
from services.alert_engine import AlertEngine

engine = AlertEngine()
MONTH = "2026-12"


def check(spend, limits=None, fired=frozenset()):
    return engine.check(1, MONTH, limits or {1: 1000}, spend, set(fired), {1: "Food"})


def test_nothing_below_25_percent():
    assert check({1: 249}) == []


def test_exactly_25_percent_fires_one_info_alert():
    (alert,) = check({1: 250})
    assert alert.threshold == 25 and alert.level == "info" and not alert.is_read
    assert alert.category_name == "Food"


def test_already_fired_thresholds_never_repeat():
    assert check({1: 300}, fired={(1, 25)}) == []


def test_big_jump_records_all_but_shows_only_the_highest():
    alerts = check({1: 800})                       # 0% -> 80% in one go
    assert [a.threshold for a in alerts] == [25, 50, 75]
    assert [a.is_read for a in alerts] == [True, True, False]


def test_over_budget_is_critical():
    alerts = check({1: 1200}, fired={(1, 25), (1, 50), (1, 75)})
    assert [(a.threshold, a.level) for a in alerts] == [(100, "critical")]


def test_categories_without_limits_are_ignored():
    assert check({2: 99_999}) == []


def test_zero_limit_with_spending_goes_straight_to_critical():
    alerts = check({1: 1}, limits={1: 0})
    assert alerts[-1].threshold == 100 and not alerts[-1].is_read


def test_each_category_is_checked_separately():
    alerts = engine.check(1, MONTH, {1: 1000, 2: 1000}, {1: 500, 2: 100}, set())
    assert {(a.category_id, a.threshold) for a in alerts} == {(1, 25), (1, 50)}


def test_custom_thresholds():
    alerts = AlertEngine((50, 100)).check(1, MONTH, {1: 1000}, {1: 600}, set())
    assert [a.threshold for a in alerts] == [50]


# ---------------- preview (warning before saving) ---------------------------
def test_preview_small_expense_crosses_nothing():
    p = engine.preview(spent=100, limit=1000, extra=50)
    assert p.new_thresholds == [] and p.level == "none" and not p.goes_over
    assert p.remaining_after == 850


def test_preview_into_warning_zone():
    p = engine.preview(spent=600, limit=1000, extra=200)
    assert p.new_thresholds == [75] and p.level == "warning" and not p.goes_over


def test_preview_going_over_budget():
    p = engine.preview(spent=900, limit=1000, extra=200)
    assert p.goes_over and p.level == "critical" and p.remaining_after == -100


def test_preview_exactly_reaching_the_limit_counts_as_100_percent():
    assert engine.preview(spent=900, limit=1000, extra=100).goes_over


def test_preview_without_a_limit():
    p = engine.preview(spent=0, limit=None, extra=500)
    assert p.percent_after is None and not p.goes_over


# ---------------- fixed costs (client: alert only if the price goes up) -----
def test_fixed_cost_paid_exactly_raises_no_alert():
    assert engine.check(1, MONTH, {1: 250_000}, {1: 250_000}, set(), fixed={1: 250_000}) == []


def test_fixed_cost_increase_raises_one_alert():
    (alert,) = engine.check(1, MONTH, {}, {1: 280_000}, set(), {1: "Gym"}, fixed={1: 250_000})
    assert alert.threshold == 100 and alert.is_fixed and alert.title() == "Gym cost went up"
    assert "Rs 300 more" in alert.message()


def test_fixed_cost_uses_budget_limit_before_usual_amount():
    # Budget says 3,000 for the gym this month, usual is 2,500: paying 2,800 is fine.
    assert engine.check(1, MONTH, {1: 300_000}, {1: 280_000}, set(), fixed={1: 250_000}) == []


def test_fixed_cost_with_no_amount_is_ignored():
    assert engine.check(1, MONTH, {}, {1: 999_999}, set(), fixed={1: 0}) == []


def test_preview_for_fixed_cost():
    assert not engine.preview(0, 250_000, 250_000, fixed=True).goes_over
    assert engine.preview(0, 250_000, 260_000, fixed=True).goes_over
