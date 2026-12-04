"""Shared helpers inherited by every repository."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone


class BaseRepository:
    """Holds the connection and the three ways of running SQL.

    Subclasses inherit these so each one only contains its own queries.
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._in_atomic = False   # True while inside an atomic() block

    def _fetch_all(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self._conn.execute(sql, params).fetchall()

    def _fetch_one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        return self._conn.execute(sql, params).fetchone()

    def _execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        """Run INSERT/UPDATE/DELETE and commit unless inside atomic()."""
        cursor = self._conn.execute(sql, params)
        if not self._in_atomic:
            self._conn.commit()
        return cursor

    @contextmanager
    def atomic(self):
        """Run several statements as ONE unit: all succeed or none do.

        Example: moving a category's transactions and then deleting the
        category. If the delete failed after the move, the data would be
        half-changed; a rollback undoes the move as well.
        """
        self._in_atomic = True
        try:
            yield
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        finally:
            self._in_atomic = False

    @staticmethod
    def _now() -> str:
        """Current UTC time as ISO text, for created_at/updated_at columns."""
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
