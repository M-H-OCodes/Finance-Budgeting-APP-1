"""SQL for the categories table."""
from models.category import DEFAULT_CATEGORIES, OTHER_INCOME_NAME, Category
from repositories.base_repository import BaseRepository

# A LEFT JOIN of the table to ITSELF gives each income sub-source its
# parent's name ("Other income") in the same row.
_SELECT = """SELECT c.*, p.name AS parent_name
             FROM categories AS c
             LEFT JOIN categories AS p ON p.id = c.parent_id"""


class CategoryRepository(BaseRepository):
    """Create, list, edit and delete categories."""

    def seed_defaults(self, user_id: int) -> None:
        """Give a new user the predefined categories (SC2)."""
        with self.atomic():
            for name, kind, colour, icon, spending_type in DEFAULT_CATEGORIES:
                self._execute(
                    """INSERT INTO categories (user_id, name, kind, colour, icon,
                                               spending_type, is_default)
                       VALUES (?, ?, ?, ?, ?, ?, 1)""",
                    (user_id, name, kind, colour, icon, spending_type),
                )

    def list_for_user(self, user_id: int, kind: str | None = None) -> list[Category]:
        """All of a user's categories, optionally only one kind.

        Order: expenses first, then income. Within each, the predefined
        categories in their usual order, then custom ones in the order they
        were made. Sub-sources sort by their PARENT's id, so each one appears
        straight after its parent ("Other income", then "Other income › Tutoring").
        """
        sql = _SELECT + " WHERE c.user_id = ?"
        params: tuple = (user_id,)
        if kind:
            sql += " AND c.kind = ?"
            params += (kind,)
        sql += """ ORDER BY c.kind DESC, COALESCE(p.is_default, c.is_default) DESC,
                            COALESCE(p.id, c.id), c.parent_id IS NOT NULL, c.id"""
        return [Category.from_row(r) for r in self._fetch_all(sql, params)]

    def get(self, user_id: int, category_id: int) -> Category | None:
        """One category, but only if it belongs to this user (privacy)."""
        row = self._fetch_one(_SELECT + " WHERE c.id = ? AND c.user_id = ?",
                              (category_id, user_id))
        return Category.from_row(row) if row else None

    def other_income_parent(self, user_id: int) -> Category | None:
        """The "Other income" category that income sub-sources sit under."""
        row = self._fetch_one(_SELECT + " WHERE c.user_id = ? AND c.kind = 'income' "
                              "AND c.name = ? AND c.parent_id IS NULL",
                              (user_id, OTHER_INCOME_NAME))
        return Category.from_row(row) if row else None

    def name_exists(self, user_id: int, name: str, exclude_id: int | None = None) -> bool:
        """Case-insensitive duplicate check (SC2). The UNIQUE constraint would
        also stop it, but checking first gives a friendly message."""
        row = self._fetch_one(
            "SELECT 1 FROM categories WHERE user_id = ? AND name = ? AND id IS NOT ?",
            (user_id, name.strip(), exclude_id),
        )
        return row is not None

    def add(self, category: Category) -> int:
        cursor = self._execute(
            """INSERT INTO categories (user_id, name, kind, colour, icon, spending_type,
                                       floor_paisa, parent_id, is_default)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)""",
            (category.user_id, category.name, category.kind, category.colour,
             category.icon, category.spending_type, category.floor_paisa,
             category.parent_id),
        )
        return cursor.lastrowid

    def update(self, category: Category) -> None:
        """Edit a category. Its kind never changes, because past transactions
        would suddenly switch between income and expense."""
        self._execute(
            """UPDATE categories SET name = ?, colour = ?, icon = ?, spending_type = ?,
                                     floor_paisa = ?
               WHERE id = ? AND user_id = ?""",
            (category.name, category.colour, category.icon, category.spending_type,
             category.floor_paisa, category.id, category.user_id),
        )

    def update_spending_profile(self, user_id: int, category_id: int,
                                spending_type: str, floor_paisa: int) -> None:
        """Save one answer from the "Tailor my categories" questionnaire."""
        self._execute(
            """UPDATE categories SET spending_type = ?, floor_paisa = ?
               WHERE id = ? AND user_id = ? AND kind = 'expense'""",
            (spending_type, floor_paisa, category_id, user_id),
        )

    def transaction_count(self, user_id: int, category_id: int) -> int:
        row = self._fetch_one(
            "SELECT COUNT(*) AS n FROM transactions WHERE user_id = ? AND category_id = ?",
            (user_id, category_id),
        )
        return row["n"]

    def child_count(self, user_id: int, category_id: int) -> int:
        row = self._fetch_one(
            "SELECT COUNT(*) AS n FROM categories WHERE user_id = ? AND parent_id = ?",
            (user_id, category_id),
        )
        return row["n"]

    def reassign_and_delete(self, user_id: int, old_id: int, new_id: int | None) -> int:
        """Move every transaction (and recurring rule) from old_id to new_id,
        then delete old_id, all in ONE database transaction. Returns how many
        transactions were moved. new_id may be None only if nothing uses it."""
        with self.atomic():
            moved = 0
            if new_id is not None:
                moved = self._execute(
                    "UPDATE transactions SET category_id = ? WHERE user_id = ? AND category_id = ?",
                    (new_id, user_id, old_id),
                ).rowcount
                self._execute(
                    "UPDATE recurring_rules SET category_id = ? WHERE user_id = ? AND category_id = ?",
                    (new_id, user_id, old_id),
                )
            self._execute("DELETE FROM categories WHERE id = ? AND user_id = ?",
                          (old_id, user_id))
            return moved
