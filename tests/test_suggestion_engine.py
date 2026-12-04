"""Tests for services/suggestion_engine.py (SC11)."""
from services.suggestion_engine import CutCandidate, SuggestionEngine

engine = SuggestionEngine()


def cand(cid, name, kind, spent, projected, floor=0, limit=None):
    return CutCandidate(cid, name, kind, spent, projected, floor, limit)


def total_cut(plan):
    return sum(s.cut_paisa for s in plan.suggestions)


def test_no_shortfall_means_no_suggestions():
    plan = engine.plan(0, [cand(1, "Fun", "flexible", 0, 100_000)], 20)
    assert plan.suggestions == [] and plan.reachable


def test_cut_is_shared_in_proportion_to_size():
    plan = engine.plan(30_000, [cand(1, "Fun", "flexible", 0, 200_000),
                                cand(2, "Care", "flexible", 0, 100_000)], 20)
    cuts = {s.name: s.cut_paisa for s in plan.suggestions}
    assert cuts == {"Fun": 20_000, "Care": 10_000}          # 2 : 1
    assert plan.reachable


def test_parts_always_add_up_exactly():
    shares = SuggestionEngine.largest_remainder(10, {1: 1, 2: 1, 3: 1})
    assert sum(shares.values()) == 10 and sorted(shares.values()) == [3, 3, 4]


def test_floor_caps_a_category_and_the_rest_is_redistributed():
    # Fun can only lose Rs 100 (projected 1,000, floor 900); Care takes the rest.
    plan = engine.plan(50_000, [cand(1, "Fun", "flexible", 0, 100_000, floor=90_000),
                                cand(2, "Care", "flexible", 0, 100_000)], 10)
    cuts = {s.name: s.cut_paisa for s in plan.suggestions}
    assert cuts == {"Fun": 10_000, "Care": 40_000}


def test_money_already_spent_cannot_be_cut():
    c = cand(1, "Fun", "flexible", spent=80_000, projected=100_000)
    assert c.room == 20_000


def test_essentials_are_only_used_after_flexible_runs_out():
    plan = engine.plan(50_000, [cand(1, "Fun", "flexible", 0, 20_000),
                                cand(2, "Food", "essential", 0, 900_000, floor=600_000)], 10)
    cuts = {s.name: s.cut_paisa for s in plan.suggestions}
    assert cuts == {"Food": 30_000, "Fun": 20_000}


def test_fixed_costs_are_never_cut():
    plan = engine.plan(10_000, [cand(1, "Rent", "fixed", 800_000, 800_000)], 10)
    assert plan.suggestions == [] and plan.uncovered == 10_000 and not plan.reachable


def test_overspending_categories_take_a_bigger_share():
    over = cand(1, "Fun", "flexible", 0, 100_000, limit=50_000)     # weight 150,000
    fine = cand(2, "Care", "flexible", 0, 100_000, limit=200_000)   # weight 100,000
    cuts = {s.name: s.cut_paisa for s in engine.plan(50_000, [over, fine], 10).suggestions}
    assert cuts["Fun"] > cuts["Care"]


def test_message_is_plain_language_with_daily_amount():
    plan = engine.plan(120_000, [cand(1, "Entertainment", "flexible", 0, 500_000)], 15)
    (s,) = plan.suggestions
    assert s.message == "Cut Entertainment by Rs 1,200 (about Rs 80/day) to reach your goal."


def test_cuts_round_up_to_rs_10_so_the_goal_is_met():
    plan = engine.plan(1_001, [cand(1, "Fun", "flexible", 0, 100_000)], 10)
    assert total_cut(plan) == 2_000 >= 1_001


def test_unreachable_goal_reports_what_is_left():
    plan = engine.plan(100_000, [cand(1, "Fun", "flexible", 0, 30_000)], 10)
    assert total_cut(plan) == 30_000 and plan.uncovered == 70_000


def test_project_uses_the_daily_rate():
    assert SuggestionEngine.project(10_000, 10, 30) == 30_000
    assert SuggestionEngine.project(500, 0, 30) == 500


def test_project_can_use_last_months_tail_early_in_the_month():
    # Day 2 with one Rs 600 purchase looks like Rs 300/day; with 5 quiet days
    # from last month the rate is Rs 600/7 days, a fairer guess.
    assert SuggestionEngine.project(60_000, 2, 30) == 60_000 + 30_000 * 28
    assert SuggestionEngine.project(60_000, 2, 30, tail=0, tail_days=5) == 60_000 + round(60_000 / 7 * 28)
