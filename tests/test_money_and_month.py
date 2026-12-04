"""Tests for models/money.py and models/month.py."""
from datetime import date

import pytest

from models.money import MAX_PAISA, Money
from models.month import Month


# ---------------- Money.parse: normal, boundary and invalid data -----------
@pytest.mark.parametrize("text, expected", [
    ("1250", 125000),            # normal
    ("12,500", 1250000),         # thousands separator
    ("Rs 12,500.50", 1250050),   # prefix + paisa
    ("PKR 99.9", 9990),          # one decimal place
    ("0.01", 1),                 # smallest non-zero amount (boundary)
    ("10000000", MAX_PAISA),     # largest allowed amount (boundary)
    ("0", 0),                    # zero parses; models decide if it's allowed
])
def test_parse_valid(text, expected):
    assert Money.parse(text) == expected


@pytest.mark.parametrize("text, message", [
    ("", "Enter an amount."),
    ("   ", "Enter an amount."),
    ("-50", "Amount must be more than zero."),
    ("12.345", "Use at most 2 decimal places."),
    ("abc", "Enter a number"),
    ("1.2.3", "Enter a number"),
])
def test_parse_invalid(text, message):
    with pytest.raises(ValueError, match=message):
        Money.parse(text)


def test_parse_is_exact_where_floats_are_not():
    # 0.1 + 0.2 != 0.3 with floats, but paisa integers add up exactly.
    assert Money.parse("0.10") + Money.parse("0.20") == Money.parse("0.30")


@pytest.mark.parametrize("paisa, text", [
    (1250000, "Rs 12,500"), (1250050, "Rs 12,500.50"), (5, "Rs 0.05"),
    (0, "Rs 0"), (-30000, "−Rs 300"),
])
def test_format(paisa, text):
    assert Money.format(paisa) == text


def test_to_input_round_trips():
    for paisa in (0, 1, 99, 100, 1250050, MAX_PAISA):
        assert Money.parse(Money.to_input(paisa)) == paisa


# ---------------- Month -------------------------------------------------------
def test_month_key_and_label():
    m = Month(2026, 12)
    assert m.key == "2026-12"
    assert m.label == "December 2026"
    assert Month.from_key("2026-12") == m


def test_month_days_handles_leap_years():
    assert Month(2028, 2).days == 29
    assert Month(2027, 2).days == 28


def test_month_previous_and_next_cross_years():
    assert Month(2027, 1).previous() == Month(2026, 12)
    assert Month(2026, 12).next() == Month(2027, 1)


def test_month_ordering():
    assert Month(2026, 11) < Month(2026, 12) < Month(2027, 1)


@pytest.mark.parametrize("key", ["2026-13", "2026-1", "26-12", "hello", ""])
def test_month_rejects_bad_keys(key):
    with pytest.raises(ValueError):
        Month.from_key(key)


def test_days_left_includes_today():
    m = Month(2026, 12)
    assert m.days_left(date(2026, 12, 1)) == 31     # first day
    assert m.days_left(date(2026, 12, 31)) == 1     # last day
    assert m.days_left(date(2027, 1, 5)) == 0       # month is over
    assert m.days_left(date(2026, 11, 20)) == 31    # month not started
