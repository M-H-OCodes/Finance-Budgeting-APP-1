"""Shared pytest fixtures.

Each test gets a brand-new temporary database file, so tests can never
affect each other or the real data in instance/.
"""
from datetime import date

import pytest

import db
from app import create_app
from models.user import User
from repositories import CategoryRepository, UserRepository


@pytest.fixture
def app(tmp_path):
    """A Flask app using a throw-away database. CSRF is switched off here
    because the test client cannot read tokens; one test switches it back on
    to prove protection works."""
    return create_app({"TESTING": True, "WTF_CSRF_ENABLED": False,
                       "DATABASE": str(tmp_path / "test.sqlite3")})


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def conn(tmp_path):
    """A bare database connection for repository tests (no Flask)."""
    connection = db.connect(str(tmp_path / "repo.sqlite3"))
    db.init_schema(connection)
    yield connection
    connection.close()


@pytest.fixture
def user_id(conn):
    """A saved user with the default categories."""
    user = User("sara", monthly_income_paisa=4_000_000, savings_target_paisa=500_000)
    user.set_password("abc12345")
    uid = UserRepository(conn).add(user)
    CategoryRepository(conn).seed_defaults(uid)
    return uid


def category_id(conn, uid, name):
    """Look up one of a user's categories by name."""
    for c in CategoryRepository(conn).list_for_user(uid):
        if c.name == name:
            return c.id
    raise KeyError(name)


def register(client, username="ali", password="abc12345", income="40,000", target="5,000"):
    """Register and stay logged in (the test client keeps the cookie)."""
    return client.post("/register", data={"username": username, "password": password,
                                          "confirm": password, "monthly_income": income,
                                          "savings_target": target})


TODAY = date.today()
