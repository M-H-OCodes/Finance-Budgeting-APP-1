"""Tests for the SQL in repositories/ and the constraints in schema.sql."""
import sqlite3
from datetime import date

import pytest

from models.alert import Alert
from models.budget import Budget
from models.category import DEFAULT_CATEGORIES, Category
from models.month import Month
from models.transaction import Transaction
from models.user import User
from repositories import (AlertRepository, BudgetRepository, CategoryRepository,
                          TransactionRepository, UserRepository)
from tests.conftest import category_id

DEC = Month(2026, 12)


def add_txn(conn, uid, cat, amount, d=date(2026, 12, 3), desc="Item"):
    return TransactionRepository(conn).add(Transaction(uid, cat, amount, d, desc))


# ---------------- users ------------------------------------------------------
def test_usernames_are_unique_ignoring_case(conn, user_id):
    assert UserRepository(conn).username_taken("SARA")
    with pytest.raises(sqlite3.IntegrityError):
        UserRepository(conn).add(User("Sara", "hash", 100))


# ---------------- categories (SC2) -------------------------------------------
def test_new_user_gets_every_default_category(conn, user_id):
    names = {c.name for c in CategoryRepository(conn).list_for_user(user_id)}
    assert names == {row[0] for row in DEFAULT_CATEGORIES}


def test_duplicate_names_are_caught_case_insensitively(conn, user_id):
    repo = CategoryRepository(conn)
    assert repo.name_exists(user_id, "food") and repo.name_exists(user_id, " FOOD ")
    assert not repo.name_exists(user_id, "Books")
    food = category_id(conn, user_id, "Food")
    assert not repo.name_exists(user_id, "Food", exclude_id=food)   # editing itself is fine


def test_database_also_blocks_duplicates(conn, user_id):
    with pytest.raises(sqlite3.IntegrityError):
        CategoryRepository(conn).add(Category(user_id, "fOoD", "expense", "#4F46E5", "food"))


def test_income_sub_source_is_listed_after_its_parent(conn, user_id):
    repo = CategoryRepository(conn)
    parent = repo.other_income_parent(user_id)
    repo.add(Category(user_id, "Tutoring", "income", "#0E7490", "teach", parent_id=parent.id))
    incomes = repo.list_for_user(user_id, "income")
    names = [c.display_name for c in incomes]
    assert names.index("Other income › Tutoring") == names.index("Other income") + 1


def test_reassign_and_delete_moves_transactions(conn, user_id):
    repo = CategoryRepository(conn)
    misc, food = category_id(conn, user_id, "Miscellaneous"), category_id(conn, user_id, "Food")
    add_txn(conn, user_id, misc, 100)
    add_txn(conn, user_id, misc, 200)
    assert repo.reassign_and_delete(user_id, misc, food) == 2
    assert repo.get(user_id, misc) is None
    assert repo.transaction_count(user_id, food) == 2


def test_a_used_category_cannot_be_deleted_without_moving(conn, user_id):
    misc = category_id(conn, user_id, "Miscellaneous")
    add_txn(conn, user_id, misc, 100)
    with pytest.raises(sqlite3.IntegrityError):
        CategoryRepository(conn).reassign_and_delete(user_id, misc, None)
    # The rollback kept everything as it was.
    assert CategoryRepository(conn).get(user_id, misc) is not None


def test_parent_with_sub_sources_cannot_be_deleted(conn, user_id):
    repo = CategoryRepository(conn)
    parent = repo.other_income_parent(user_id)
    repo.add(Category(user_id, "Tutoring", "income", "#0E7490", "teach", parent_id=parent.id))
    with pytest.raises(sqlite3.IntegrityError):
        repo.reassign_and_delete(user_id, parent.id, None)


def test_users_cannot_see_each_others_categories(conn, user_id):
    other = UserRepository(conn).add(User("bilal", "hash", 100))
    CategoryRepository(conn).seed_defaults(other)
    food_of_sara = category_id(conn, user_id, "Food")
    assert CategoryRepository(conn).get(other, food_of_sara) is None


# ---------------- transactions + view ---------------------------------------
def test_month_list_and_totals_use_the_view(conn, user_id):
    food = category_id(conn, user_id, "Food")
    stipend = category_id(conn, user_id, "Stipend")
    add_txn(conn, user_id, food, 30_000, date(2026, 12, 1))
    add_txn(conn, user_id, food, 20_000, date(2026, 12, 31))
    add_txn(conn, user_id, food, 99_999, date(2026, 11, 30))    # other month
    add_txn(conn, user_id, stipend, 4_000_000, date(2026, 12, 1))
    repo = TransactionRepository(conn)

    assert len(repo.list_for_month(user_id, DEC)) == 3
    assert repo.spend_by_category(user_id, DEC) == {food: 50_000}
    assert repo.totals_for_month(user_id, DEC) == {"income": 4_000_000, "expense": 50_000}


def test_database_rejects_invalid_amounts(conn, user_id):
    food = category_id(conn, user_id, "Food")
    with pytest.raises(sqlite3.IntegrityError):
        add_txn(conn, user_id, food, 0)


def test_delete_only_affects_own_transactions(conn, user_id):
    food = category_id(conn, user_id, "Food")
    txn_id = add_txn(conn, user_id, food, 500)
    assert TransactionRepository(conn).delete(user_id + 1, txn_id) is False
    assert TransactionRepository(conn).delete(user_id, txn_id) is True


# ---------------- budgets (SC3) ---------------------------------------------
def test_budget_save_and_update(conn, user_id):
    repo = BudgetRepository(conn)
    food = category_id(conn, user_id, "Food")
    repo.save(Budget(user_id, DEC, 3_500_000, 500_000, {food: 1_000_000}))
    repo.save(Budget(user_id, DEC, 3_000_000, 500_000, {food: 800_000}))   # upsert
    loaded = repo.get_for_month(user_id, DEC)
    assert loaded.total_limit_paisa == 3_000_000
    assert loaded.category_limits == {food: 800_000}


def test_latest_before_finds_previous_budget(conn, user_id):
    repo = BudgetRepository(conn)
    repo.save(Budget(user_id, Month(2026, 10), 1_000_000))
    repo.save(Budget(user_id, Month(2026, 11), 2_000_000))
    assert repo.latest_before(user_id, DEC).month == Month(2026, 11)
    assert repo.latest_before(user_id, Month(2026, 10)) is None


# ---------------- alerts (SC6) ----------------------------------------------
def test_same_alert_is_only_stored_once(conn, user_id):
    food = category_id(conn, user_id, "Food")
    repo = AlertRepository(conn)
    alert = Alert(user_id, food, DEC.key, 75, 800, 1000)
    assert repo.insert_if_new(alert) is True
    assert repo.insert_if_new(alert) is False        # UNIQUE constraint ignored it
    assert repo.fired_keys(user_id, DEC.key) == {(food, 75)}


def test_unread_and_mark_read(conn, user_id):
    food = category_id(conn, user_id, "Food")
    repo = AlertRepository(conn)
    repo.insert_if_new(Alert(user_id, food, DEC.key, 50, 500, 1000))
    repo.insert_if_new(Alert(user_id, food, DEC.key, 100, 1000, 1000))
    assert [a.threshold for a in repo.unread(user_id)] == [100, 50]
    assert repo.unread_count(user_id) == 2
    repo.mark_all_read(user_id)
    assert repo.unread_count(user_id) == 0


def test_highest_alert_per_category(conn, user_id):
    food = category_id(conn, user_id, "Food")
    fun = category_id(conn, user_id, "Entertainment")
    repo = AlertRepository(conn)
    for cid, t in ((food, 25), (food, 50), (food, 75), (fun, 25)):
        repo.insert_if_new(Alert(user_id, cid, DEC.key, t, 1, 100))
    got = {(a.category_id, a.threshold) for a in repo.highest_per_category(user_id, DEC.key)}
    assert got == {(food, 75), (fun, 25)}


def test_connect_creates_a_missing_folder(tmp_path):
    """A fresh download has no instance/ folder (bug found by GitHub Actions)."""
    import db
    path = tmp_path / "does" / "not" / "exist" / "k.sqlite3"
    conn = db.connect(str(path))
    db.init_schema(conn)
    conn.close()
    assert path.exists()
