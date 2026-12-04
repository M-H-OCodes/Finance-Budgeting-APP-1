"""The Transaction model: one income or expense."""
from datetime import date, timedelta

from models.base import BaseModel
from models.money import MAX_PAISA, Money

EARLIEST_DATE = date(2000, 1, 1)
MAX_DESCRIPTION = 100


class Transaction(BaseModel):
    """A single income or expense.

    Whether it is income or expense comes from its category, so the database
    never stores that fact twice. The category_* fields are filled in by the
    repository (from a JOIN) only for display.
    """

    def __init__(self, user_id: int, category_id: int | None, amount_paisa: int,
                 txn_date: date | None, description: str, id: int | None = None,
                 recurring_rule_id: int | None = None, client_uuid: str | None = None,
                 created_at: str | None = None, updated_at: str | None = None,
                 category_name: str | None = None, category_kind: str | None = None,
                 category_colour: str | None = None, category_icon: str | None = None):
        self._id = id
        self._user_id = user_id
        self._category_id = category_id
        self._amount_paisa = amount_paisa
        self._txn_date = txn_date
        self._description = (description or "").strip()
        self._recurring_rule_id = recurring_rule_id
        self._client_uuid = client_uuid
        self._created_at = created_at
        self._updated_at = updated_at
        self._category_name = category_name
        self._category_kind = category_kind
        self._category_colour = category_colour
        self._category_icon = category_icon

    @property
    def id(self): return self._id
    @property
    def user_id(self): return self._user_id
    @property
    def category_id(self): return self._category_id
    @property
    def amount_paisa(self): return self._amount_paisa
    @property
    def txn_date(self): return self._txn_date
    @property
    def description(self): return self._description
    @property
    def recurring_rule_id(self): return self._recurring_rule_id
    @property
    def client_uuid(self): return self._client_uuid
    @property
    def created_at(self): return self._created_at
    @property
    def category_name(self): return self._category_name
    @property
    def category_kind(self): return self._category_kind
    @property
    def category_colour(self): return self._category_colour
    @property
    def category_icon(self): return self._category_icon

    @property
    def is_income(self) -> bool:
        return self._category_kind == "income"

    @property
    def signed_paisa(self) -> int:
        """Positive for income, negative for expenses."""
        return self._amount_paisa if self.is_income else -self._amount_paisa

    def month_key(self) -> str:
        """"YYYY-MM" of the transaction date."""
        return self._txn_date.strftime("%Y-%m")

    def validate(self, today: date | None = None) -> dict[str, str]:
        """Check every SC1 rule. `today` is passed in (not read from the clock)
        so tests can use any date and always get the same answer."""
        today = today or date.today()
        errors = {}

        if self._amount_paisa is None or self._amount_paisa <= 0:
            errors["amount"] = "Amount must be more than zero."
        elif self._amount_paisa > MAX_PAISA:
            errors["amount"] = f"Amount cannot be more than {Money.format(MAX_PAISA)}."

        # One day of slack allows for time-zone differences around midnight.
        latest = today + timedelta(days=1)
        if self._txn_date is None:
            errors["txn_date"] = "Choose a date."
        elif self._txn_date > latest:
            errors["txn_date"] = "Date cannot be more than 1 day in the future."
        elif self._txn_date < EARLIEST_DATE:
            errors["txn_date"] = "Date must be in the year 2000 or later."

        if not 1 <= len(self._description) <= MAX_DESCRIPTION:
            errors["description"] = f"Description must be 1–{MAX_DESCRIPTION} characters."

        if self._category_id is None:
            errors["category_id"] = "Choose a category."
        return errors

    @classmethod
    def from_row(cls, row) -> "Transaction":
        keys = row.keys()

        def opt(name):
            return row[name] if name in keys else None

        return cls(row["user_id"], row["category_id"], row["amount_paisa"],
                   date.fromisoformat(row["txn_date"]), row["description"], row["id"],
                   row["recurring_rule_id"], row["client_uuid"], row["created_at"],
                   row["updated_at"], opt("category_name"), opt("category_kind"),
                   opt("category_colour"), opt("category_icon"))

    def __repr__(self) -> str:
        return (f"Transaction(id={self._id!r}, {Money.format(self._amount_paisa)}, "
                f"{self._txn_date}, {self._description!r})")
