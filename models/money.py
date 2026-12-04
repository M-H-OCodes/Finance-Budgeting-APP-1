"""Exact money handling in whole paisa (Rs 1 = 100 paisa).

Why integers? Floats store numbers in binary, so 0.1 + 0.2 gives
0.30000000000000004. Adding hundreds of transactions as floats would slowly
drift. Integers are exact, so every total in Kifaro is exact.

static/js/money.js mirrors these two functions for instant feedback in the
browser. THIS Python file is the source of truth.
"""
import re
from decimal import Decimal

# Rs 10,000,000 is the largest single amount allowed (SC1).
MAX_PAISA = 1_000_000_000

_AMOUNT_PATTERN = re.compile(r"\d+(\.\d{1,2})?")


class Money:
    """Static helpers to convert between user text and integer paisa."""

    @staticmethod
    def parse(text) -> int:
        """Turn text such as "Rs 12,500.50" into paisa (1250050).

        Raises ValueError with a friendly message if the text is not a
        positive-or-zero amount with at most 2 decimal places.

        Algorithm:
            remove spaces, commas and a leading "Rs"/"PKR"
            IF the rest is empty -> error "Enter an amount"
            IF it does not match  digits [ "." 1-2 digits ]  -> explain why
            paisa <- Decimal(text) x 100      (Decimal is exact, unlike float)
            RETURN paisa as int
        """
        if text is None:
            raise ValueError("Enter an amount.")
        cleaned = str(text).strip().lower()
        for prefix in ("pkr", "rs.", "rs"):
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix):]
                break
        cleaned = cleaned.replace(",", "").replace(" ", "")

        if cleaned == "":
            raise ValueError("Enter an amount.")
        if not _AMOUNT_PATTERN.fullmatch(cleaned):
            if cleaned.startswith("-"):
                raise ValueError("Amount must be more than zero.")
            if re.fullmatch(r"\d+\.\d{3,}", cleaned):
                raise ValueError("Use at most 2 decimal places.")
            raise ValueError("Enter a number, like 1250 or 1,250.50.")
        return int(Decimal(cleaned) * 100)

    @staticmethod
    def format(paisa: int) -> str:
        """Format paisa for display: 1250000 -> "Rs 12,500", 1250050 -> "Rs 12,500.50".

        Paisa are only shown when they are not zero, which keeps the
        common case (whole rupees) short. Negative amounts get a minus sign.
        """
        if paisa is None:
            return "–"
        sign = "−" if paisa < 0 else ""
        rupees, rest = divmod(abs(int(paisa)), 100)
        text = f"{rupees:,}"
        if rest:
            text += f".{rest:02d}"
        return f"{sign}Rs {text}"

    @staticmethod
    def to_input(paisa) -> str:
        """Plain value for an <input>: 1250050 -> "12500.50", 1250000 -> "12500"."""
        if paisa is None:
            return ""
        rupees, rest = divmod(int(paisa), 100)
        return f"{rupees}.{rest:02d}" if rest else str(rupees)
