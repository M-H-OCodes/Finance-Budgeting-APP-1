"""Tests for services/goal_tracker.py and models/savings_goal.py (SC12)."""
from datetime import date

from models.month import Month
from models.savings_goal import SavingsGoal
from services.goal_tracker import GoalTracker

tracker = GoalTracker()
TODAY = date(2026, 12, 4)


def goal(target=20_000_000, saved=0, start=date(2026, 9, 1), by=None):
    return SavingsGoal(1, "Emergency fund", target, start, by, saved)


def test_only_finished_months_since_the_start_count():
    nets = {Month(2026, 8): 999_999, Month(2026, 9): 500_000,
            Month(2026, 10): 300_000, Month(2026, 11): -100_000, Month(2026, 12): 4_000_000}
    assert tracker.saved_so_far(goal(saved=1_000_000), nets, Month(2026, 12)) == 1_700_000


def test_progress_asap_goal_projects_a_completion_month():
    nets = {Month(2026, 9): 500_000, Month(2026, 10): 500_000, Month(2026, 11): 500_000}
    p = tracker.progress(goal(), nets, TODAY)
    assert p.saved == 1_500_000 and p.remaining == 18_500_000
    assert p.average_monthly == 500_000
    assert p.required_per_month is None and p.on_track is None
    # 18,500,000 / 500,000 = 37 months -> Dec 2026 + 36 = Dec 2029
    assert p.projected_completion == Month(2029, 12)
    assert round(p.percent, 1) == 7.5


def test_required_per_month_with_a_target_date():
    p = tracker.progress(goal(target=1_200_000, by=date(2027, 5, 31)), {}, TODAY,
                         fallback_monthly=200_000)
    assert p.months_left == 6 and p.required_per_month == 200_000 and p.on_track is True


def test_not_reachable_when_saving_nothing():
    p = tracker.progress(goal(), {Month(2026, 11): -50_000}, TODAY)
    assert p.projected_completion is None


def test_achieved_goal():
    p = tracker.progress(goal(target=100, saved=500), {}, TODAY)
    assert p.achieved and p.percent == 100.0 and p.remaining == 0


def test_month_arithmetic():
    assert tracker.months_between(Month(2026, 12), Month(2027, 3)) == 3
    assert tracker.add_months(Month(2026, 12), 13) == Month(2028, 1)


def test_goal_validation():
    assert goal().validate(TODAY) == {}
    assert "target_date" in goal(by=date(2026, 12, 1)).validate(TODAY)
    assert "target" in goal(target=0).validate(TODAY)
    assert goal(by=None).is_asap
