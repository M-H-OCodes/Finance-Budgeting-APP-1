"""The Category model, the icon/colour choices and the predefined list."""
import re

from models.base import BaseModel
from models.money import MAX_PAISA

KINDS = ("expense", "income")

# How "cuttable" an expense is. Used by the savings suggestions (Milestone 5).
SPENDING_TYPES = {
    "fixed": "Fixed: a set amount I must pay (rent, membership, subscription)",
    "essential": "Essential: I need it, but could spend a little less",
    "flexible": "Flexible: I could cut this if I had to",
}

# Icon key -> emoji. A fixed list keeps the database clean (no random text).
ICONS = {
    "home": "🏠", "food": "🍽️", "fuel": "⛽", "book": "📚", "wrench": "🔧",
    "gym": "🏋️", "care": "🧴", "film": "🎬", "box": "📦", "cart": "🛒",
    "coffee": "☕", "phone": "📱", "shirt": "👕", "health": "🩺", "bus": "🚌",
    "gift": "🎁", "game": "🎮", "travel": "✈️", "wallet": "💰", "briefcase": "💼",
    "teach": "🧑‍🏫", "laptop": "💻", "chart": "📈", "star": "⭐",
}

# Colour palette for categories. Every colour has at least 4.5:1 contrast
# with white text, so labels on top of them stay readable (WCAG AA).
COLOURS = (
    "#4F46E5", "#C2410C", "#0369A1", "#7C3AED", "#475569", "#BE185D",
    "#4D7C0F", "#A21CAF", "#57534E", "#047857", "#0E7490", "#B45309",
)

# (name, kind, colour, icon, spending_type) — agreed with the client.
DEFAULT_CATEGORIES = (
    ("Hostel Room Fee", "expense", "#4F46E5", "home", "fixed"),
    ("Food", "expense", "#C2410C", "food", "essential"),
    ("Transport/Fuel", "expense", "#0369A1", "fuel", "essential"),
    ("Education", "expense", "#7C3AED", "book", "essential"),
    ("Vehicle Maintenance", "expense", "#475569", "wrench", "essential"),
    ("Gym", "expense", "#BE185D", "gym", "fixed"),
    ("Personal Care", "expense", "#4D7C0F", "care", "flexible"),
    ("Entertainment", "expense", "#A21CAF", "film", "flexible"),
    ("Miscellaneous", "expense", "#57534E", "box", "flexible"),
    ("Stipend", "income", "#047857", "wallet", "flexible"),
    ("Other income", "income", "#0E7490", "briefcase", "flexible"),
)
OTHER_INCOME_NAME = "Other income"

_HEX_COLOUR = re.compile(r"#[0-9A-Fa-f]{6}")


class Category(BaseModel):
    """An expense or income category belonging to one user."""

    def __init__(self, user_id: int, name: str, kind: str, colour: str, icon: str,
                 spending_type: str = "flexible", floor_paisa: int = 0,
                 parent_id: int | None = None, is_default: bool = False,
                 id: int | None = None, parent_name: str | None = None):
        self._id = id
        self._user_id = user_id
        self._name = (name or "").strip()
        self._kind = kind
        self._colour = colour
        self._icon = icon
        # Income is never "cut", so its spending type and floor are fixed values.
        self._spending_type = "flexible" if kind == "income" else spending_type
        self._floor_paisa = 0 if kind == "income" else floor_paisa
        self._parent_id = parent_id
        self._is_default = bool(is_default)
        self._parent_name = parent_name

    @property
    def id(self): return self._id
    @property
    def user_id(self): return self._user_id
    @property
    def name(self): return self._name
    @property
    def kind(self): return self._kind
    @property
    def colour(self): return self._colour
    @property
    def icon(self): return self._icon
    @property
    def spending_type(self): return self._spending_type
    @property
    def floor_paisa(self): return self._floor_paisa
    @property
    def parent_id(self): return self._parent_id
    @property
    def is_default(self): return self._is_default

    @property
    def icon_char(self) -> str:
        """The emoji for this category's icon key."""
        return ICONS.get(self._icon, "📦")

    @property
    def display_name(self) -> str:
        """"Other income › Tutoring" for an income sub-source, else just the name."""
        return f"{self._parent_name} › {self._name}" if self._parent_name else self._name

    @property
    def is_cuttable(self) -> bool:
        """Fixed payments can never be reduced, so they are never suggested for cuts."""
        return self._kind == "expense" and self._spending_type != "fixed"

    def validate(self, today=None) -> dict[str, str]:
        errors = {}
        if not 1 <= len(self._name) <= 30:
            errors["name"] = "Name must be 1–30 characters."
        elif "›" in self._name:
            errors["name"] = "Name cannot contain the › symbol."
        if self._kind not in KINDS:
            errors["kind"] = "Choose expense or income."
        if not _HEX_COLOUR.fullmatch(self._colour or ""):
            errors["colour"] = "Choose a colour."
        if self._icon not in ICONS:
            errors["icon"] = "Choose an icon."
        if self._spending_type not in SPENDING_TYPES:
            errors["spending_type"] = "Choose fixed, essential or flexible."
        if not 0 <= self._floor_paisa <= MAX_PAISA:
            errors["floor"] = "Minimum must be between Rs 0 and Rs 10,000,000."
        if self._kind == "expense" and self._parent_id is not None:
            errors["parent_id"] = "Only income sources can sit under another category."
        return errors

    @classmethod
    def from_row(cls, row) -> "Category":
        keys = row.keys()
        return cls(row["user_id"], row["name"], row["kind"], row["colour"], row["icon"],
                   row["spending_type"], row["floor_paisa"], row["parent_id"],
                   row["is_default"], row["id"],
                   row["parent_name"] if "parent_name" in keys else None)

    def __repr__(self) -> str:
        return f"Category(id={self._id!r}, name={self._name!r}, kind={self._kind!r})"
