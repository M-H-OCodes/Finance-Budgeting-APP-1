"""Tests for validation rules in the models (SC1, SC2, SC3)."""
from datetime import date

import pytest

from models.alert import Alert
from models.budget import Budget
from models.category import Category
from models.money import MAX_PAISA
from models.month import Month
from models.transaction import Transaction
from models.user import User

TODAY = date(2026, 12, 4)


def txn(amount=50000, d=TODAY, desc="Lunch", category=1):
    return Transaction(1, category, amount, d, desc)


# ---------------- Transaction (SC1) -------------------------------------------
def test_valid_transaction_has_no_errors():
    assert txn().validate(TODAY) == {}


@pytest.mark.parametrize("amount, ok", [
    (1, True),                 # Rs 0.01: smallest allowed
    (MAX_PAISA, True),         # Rs 10,000,000: largest allowed
    (0, False),                # zero
    (-100, False),             # negative
    (MAX_PAISA + 1, False),    # one paisa too many
])
def test_amount_boundaries(amount, ok):
    assert ("amount" not in txn(amount=amount).validate(TODAY)) is ok


@pytest.mark.parametrize("d, ok", [
    (TODAY, True),
    (date(2026, 12, 5), True),     # tomorrow: allowed (time-zone slack)
    (date(2026, 12, 6), False),    # 2 days ahead: not allowed
    (date(2000, 1, 1), True),
    (date(1999, 12, 31), False),
    (None, False),
])
def test_date_rules(d, ok):
    assert ("txn_date" not in txn(d=d).validate(TODAY)) is ok


@pytest.mark.parametrize("desc, ok", [
    ("A", True), ("x" * 100, True), ("", False), ("   ", False), ("x" * 101, False),
])
def test_description_length(desc, ok):
    assert ("description" not in txn(desc=desc).validate(TODAY)) is ok


def test_description_is_trimmed():
    assert txn(desc="  Fuel  ").description == "Fuel"


def test_missing_category_is_an_error():
    assert "category_id" in txn(category=None).validate(TODAY)


# ---------------- Category (SC2) ----------------------------------------------
def cat(**kw):
    values = dict(user_id=1, name="Books", kind="expense", colour="#4F46E5", icon="book")
    values.update(kw)
    return Category(**values)


def test_valid_category():
    assert cat().validate() == {}


@pytest.mark.parametrize("kw, field", [
    ({"name": ""}, "name"), ({"name": "x" * 31}, "name"), ({"name": "A › B"}, "name"),
    ({"kind": "other"}, "kind"), ({"colour": "red"}, "colour"), ({"icon": "rocket"}, "icon"),
    ({"spending_type": "maybe"}, "spending_type"), ({"floor_paisa": -1}, "floor"),
    ({"parent_id": 5}, "parent_id"),     # expenses cannot be nested
])
def test_invalid_category(kw, field):
    assert field in cat(**kw).validate()


def test_fixed_categories_are_never_cuttable():
    assert cat(spending_type="fixed").is_cuttable is False
    assert cat(spending_type="essential").is_cuttable is True
    assert cat(spending_type="flexible").is_cuttable is True


def test_income_ignores_spending_type_and_floor():
    income = cat(kind="income", spending_type="fixed", floor_paisa=500)
    assert income.spending_type == "flexible" and income.floor_paisa == 0
    assert income.is_cuttable is False


def test_income_sub_source_display_name():
    sub = cat(kind="income", name="Tutoring", parent_id=10, parent_name="Other income")
    assert sub.validate() == {}
    assert sub.display_name == "Other income › Tutoring"


# ---------------- Budget (SC3) ------------------------------------------------
def test_limits_exceeding_total_is_detected():
    b = Budget(1, Month(2026, 12), 3_500_000, 500_000, {1: 2_000_000, 2: 2_000_000})
    assert b.limits_total() == 4_000_000
    assert b.limits_exceed_total() is True
    assert b.unallocated_paisa() == -500_000


def test_limits_equal_to_total_is_fine():
    b = Budget(1, Month(2026, 12), 4_000_000, 0, {1: 2_000_000, 2: 2_000_000})
    assert b.limits_exceed_total() is False


def test_copy_for_keeps_numbers_but_not_id():
    b = Budget(1, Month(2026, 11), 3_500_000, 500_000, {1: 900_000}, id=7)
    copy = b.copy_for(Month(2026, 12))
    assert copy.id is None and copy.month == Month(2026, 12)
    assert copy.category_limits == {1: 900_000}


def test_category_limits_cannot_be_changed_from_outside():
    b = Budget(1, Month(2026, 12), 100, 0, {1: 50})
    b.category_limits[1] = 999_999          # changes the COPY only
    assert b.limit_for(1) == 50


@pytest.mark.parametrize("total, ok", [(1, True), (0, False), (-5, False)])
def test_budget_total_must_be_positive(total, ok):
    assert ("total_limit" not in Budget(1, Month(2026, 12), total).validate()) is ok


# ---------------- User (E1) ---------------------------------------------------
def test_password_is_hashed_not_stored():
    u = User("ali", monthly_income_paisa=4_000_000)
    u.set_password("abc12345")
    assert u.password_hash != "abc12345"
    assert u.check_password("abc12345") and not u.check_password("wrong123")
    assert "abc12345" not in repr(u) and u.password_hash not in repr(u)


@pytest.mark.parametrize("pw, ok", [
    ("abc12345", True), ("abcdefgh", False), ("12345678", False), ("ab1", False),
])
def test_password_rules(pw, ok):
    assert (User.password_problem(pw) is None) is ok


def test_savings_target_cannot_exceed_income():
    u = User("ali", monthly_income_paisa=4_000_000, savings_target_paisa=5_000_000)
    assert "savings_target" in u.validate()


def test_income_is_required():
    assert "monthly_income" in User("ali", monthly_income_paisa=0).validate()


# ---------------- Alert (SC6) -------------------------------------------------
@pytest.mark.parametrize("threshold, level", [
    (25, "info"), (50, "info"), (75, "warning"), (100, "critical"),
])
def test_alert_levels_escalate(threshold, level):
    assert Alert(1, 1, "2026-12", threshold, 0, 100).level == level


def test_alert_rejects_unknown_threshold():
    with pytest.raises(ValueError):
        Alert(1, 1, "2026-12", 80, 0, 100)


def test_critical_message_says_how_much_over():
    a = Alert(1, 1, "2026-12", 100, 630_000, 600_000, category_name="Food")
    assert "Rs 300 over" in a.message() and a.title() == "Food budget used up"


def test_exactly_at_limit_does_not_say_over():
    a = Alert(1, 1, "2026-12", 100, 600_000, 600_000, category_name="Food")
    assert "over" not in a.message() and "used all Rs 6,000" in a.message()
