"""Database connection handling.

One SQLite connection is opened per request and stored on Flask's `g`
object, then closed automatically when the request ends.
"""
import os
import sqlite3

import click
from flask import current_app, g

SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")


def connect(path: str) -> sqlite3.Connection:
    """Open a connection with rows that behave like dicts and foreign keys ON.

    SQLite switches foreign-key checking OFF by default, so it must be turned
    on for every new connection or the FOREIGN KEY rules would be ignored.
    """
    folder = os.path.dirname(path)
    if folder:
        # A fresh download has no instance/ folder yet: create it, otherwise
        # SQLite fails with "unable to open database file".
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> sqlite3.Connection:
    """Return this request's connection, opening it on first use."""
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None) -> None:
    """Close the request's connection (registered as a teardown function)."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    """Run schema.sql. Every statement uses IF NOT EXISTS, so it is safe to
    run on every start-up: existing tables and data are left untouched."""
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()


@click.command("init-db")
def init_db_command() -> None:
    """Command line: `flask --app app init-db` creates the tables."""
    init_schema(get_db())
    click.echo("Database ready.")


def init_app(app) -> None:
    """Hook the database into the Flask app and make sure the tables exist."""
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    conn = connect(app.config["DATABASE"])
    try:
        init_schema(conn)
    finally:
        conn.close()
