"""Tests for services/forecasting.py (SC7)."""
from services.forecasting import (LinearForecast, MonthSnapshot, SpendingForecaster,
                                  WeightedMovingAverageForecast)

linear, wma = LinearForecast(), WeightedMovingAverageForecast()


def snap(daily_total, daily_variable=None, days=30, upcoming=0, income=4_000_000, budget=None):
    return MonthSnapshot(days, len(daily_total), daily_total,
                         daily_variable if daily_variable is not None else daily_total,
                         upcoming, income, budget)


def test_linear_extrapolates_the_average():
    s = snap([1000] * 10)                          # Rs 10/day for 10 days, 20 left
    r = linear.predict(s)
    assert r.predicted_spend == 30_000 and r.predicted_savings == 4_000_000 - 30_000
    assert r.enough_data and r.method == "linear"


def test_steady_spending_has_no_range():
    r = linear.predict(snap([1000] * 10))
    assert r.low_savings == r.high_savings == r.predicted_savings


def test_wma_weights_recent_days_more():
    values = [0, 0, 0, 0, 0, 0, 700]
    # weights 1..7, only the last (weight 7) is non-zero: 7*700/28 = 175
    assert wma.weighted_average(values) == 175


def test_wma_ignores_rent_but_adds_known_payments():
    total = [800_000] + [1000] * 9                   # rent on day 1 + Rs 10/day
    variable = [0] + [1000] * 9
    s = snap(total, variable, upcoming=250_000)      # gym fee still to come
    lin, w = linear.predict(s), wma.predict(s)
    # Linear thinks rent happens every ~10 days, so it predicts far too much.
    assert lin.predicted_spend > 2_000_000
    assert w.predicted_spend == 809_000 + round(wma.weighted_average(variable) * 20) + 250_000


def test_range_widens_with_uneven_spending():
    r = wma.predict(snap([0, 5000, 0, 5000, 0, 5000, 0]))
    assert r.low_savings < r.predicted_savings < r.high_savings


def test_low_end_never_below_what_is_already_spent():
    s = snap([100, 9000, 100, 9000], upcoming=50_000)
    r = linear.predict(s)
    assert s.expected_income - r.high_savings >= s.spent_so_far + s.known_upcoming


def test_day_one_falls_back_to_the_budget():
    r = wma.predict(snap([800_000], budget=3_500_000))
    assert r.method == "budget" and not r.enough_data
    assert r.predicted_spend == 3_500_000


def test_month_with_no_data_and_no_budget():
    r = linear.predict(snap([0, 0, 0, 0, 0], upcoming=250_000))
    assert r.method == "budget" and r.predicted_spend == 250_000


def test_fallback_never_predicts_less_than_already_spent():
    r = linear.predict(snap([5_000_000], budget=3_500_000))
    assert r.predicted_spend == 5_000_000


def test_snapshot_at_moves_later_fixed_costs_into_known_upcoming():
    total = [1000] * 4 + [250_000] + [1000] * 5       # gym fee on day 5
    variable = [1000] * 4 + [0] + [1000] * 5
    s = SpendingForecaster.snapshot_at(total, variable, 3)
    assert s.day == 3 and s.spent_so_far == 3000 and s.known_upcoming == 250_000


def test_backtest_prefers_wma_when_rent_distorts_linear():
    month_total = [800_000] + [2000] * 29
    month_variable = [0] + [2000] * 29
    errors = SpendingForecaster().backtest([(month_total, month_variable)] * 2)
    assert errors["wma"] < errors["linear"]
    results = SpendingForecaster().forecast_all(snap([1000] * 5))
    assert SpendingForecaster().choose(results, errors).method == "wma"


def test_backtest_skips_empty_months_and_defaults_to_wma():
    forecaster = SpendingForecaster()
    assert forecaster.backtest([([0] * 30, [0] * 30)]) == {}
    results = forecaster.forecast_all(snap([1000] * 5))
    assert forecaster.choose(results, {}).method == "wma"


def test_wma_window_reaches_back_into_last_month():
    # Day 2: only 2 days this month, but last month's tail fills the window,
    # so the weighted average can already be used (no budget fallback).
    s = MonthSnapshot(30, 2, [500, 500], [500, 500], previous_tail=[500] * 7,
                      expected_income=4_000_000)
    r = wma.predict(s)
    assert r.method == "wma" and r.predicted_spend == 1000 + 500 * 28


def test_forecasts_are_whole_rupees():
    r = linear.predict(snap([333, 777, 1001, 50]))
    assert r.predicted_spend % 100 == 0 and r.low_savings % 100 == 0
