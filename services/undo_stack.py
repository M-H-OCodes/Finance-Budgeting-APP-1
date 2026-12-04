"""Undo last delete (E3): a bounded stack.

Why a STACK? Undo must reverse the MOST RECENT action first: last in,
first out (LIFO). A queue (first in, first out) would restore the oldest
deletion instead, which is not what "undo" means.

The stack is bounded: when it is full, the OLDEST item is dropped, so it
can never grow without limit (it lives in the session cookie, which is small).
"""


class UndoStack:
    """A LIFO stack with a maximum size. Works on plain lists so it can be
    stored in the Flask session between requests."""

    def __init__(self, items: list | None = None, max_size: int = 5):
        self._items = list(items or [])[-max_size:]
        self._max_size = max_size

    def push(self, item) -> None:
        """Add on top. If full, forget the oldest (bottom) item."""
        self._items.append(item)
        if len(self._items) > self._max_size:
            self._items.pop(0)

    def pop(self):
        """Remove and return the top item. Raises IndexError when empty."""
        if not self._items:
            raise IndexError("Nothing to undo.")
        return self._items.pop()

    def peek(self):
        """The top item without removing it, or None when empty."""
        return self._items[-1] if self._items else None

    def is_empty(self) -> bool:
        return not self._items

    def __len__(self) -> int:
        return len(self._items)

    def to_list(self) -> list:
        """Plain list for saving in the session."""
        return list(self._items)
