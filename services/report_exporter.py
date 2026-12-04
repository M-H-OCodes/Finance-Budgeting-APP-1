"""CSV export and JSON backup/restore with validation (E4)."""
import csv
import io
import json
from datetime import date, datetime, timezone

from models.budget import Budget
from models.category import Category
from models.money import MAX_PAISA, Money
from models.month import Month
from models.recurring_rule import RecurringRule
from models.savings_goal import SavingsGoal
from models.transaction import Transaction

BACKUP_VERSION = 1
MAX_RECORDS = 50_000


class BackupError(ValueError):
    """The backup file is not valid. .errors lists every problem found."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors[:3]))
        self.errors = errors


class ReportExporter:
    """Turns a user's data into files, and checks files before restoring."""

    # ---------------- CSV ----------------------------------------------------
    @staticmethod
    def to_csv(transactions: list[Transaction]) -> str:
        """Spreadsheet-friendly CSV. Amounts are in rupees (e.g. 1250.50);
        income is positive and expenses negative so a SUM gives the net."""
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["Date (DD/MM/YYYY)", "Type", "Category", "Description", "Amount (Rs)"])
        for t in transactions:
            sign = "" if t.is_income else "-"
            writer.writerow([t.txn_date.strftime("%d/%m/%Y"),
                             "Income" if t.is_income else "Expense",
                             t.category_name, t.description,
                             sign + Money.to_input(t.amount_paisa)])
        return out.getvalue()

    # ---------------- JSON backup ---------------------------------------------
    @staticmethod
    def build_backup(user, categories, transactions, budgets, goals, rules) -> str:
        """All of one user's data as JSON. Category ids are written as "ref"
        numbers so the file can be restored into a fresh database."""
        data = {
            "app": "kifaro",
            "version": BACKUP_VERSION,
            "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "settings": {"monthly_income_paisa": user.monthly_income_paisa,
                         "savings_target_paisa": user.savings_target_paisa},
            "categories": [{"ref": c.id, "name": c.name, "kind": c.kind, "colour": c.colour,
                            "icon": c.icon, "spending_type": c.spending_type,
                            "floor_paisa": c.floor_paisa, "parent_ref": c.parent_id}
                           for c in categories],
            "transactions": [{"category_ref": t.category_id, "amount_paisa": t.amount_paisa,
                              "txn_date": t.txn_date.isoformat(), "description": t.description}
                             for t in transactions],
            "budgets": [{"month": b.month.key, "total_limit_paisa": b.total_limit_paisa,
                         "savings_target_paisa": b.savings_target_paisa,
                         "limits": {str(k): v for k, v in b.category_limits.items()}}
                        for b in budgets],
            "goals": [{"name": g.name, "target_paisa": g.target_paisa,
                       "already_saved_paisa": g.already_saved_paisa,
                       "start_date": g.start_date.isoformat(),
                       "target_date": g.target_date.isoformat() if g.target_date else None,
                       "status": g.status} for g in goals],
            "recurring_rules": [{"category_ref": r.category_id, "amount_paisa": r.amount_paisa,
                                 "description": r.description, "day_of_month": r.day_of_month,
                                 "start_month": r.start_month.key,
                                 "end_month": r.end_month.key if r.end_month else None,
                                 "last_generated_month": r.last_generated_month.key
                                 if r.last_generated_month else None,
                                 "is_active": r.is_active} for r in rules],
        }
        return json.dumps(data, indent=2, ensure_ascii=False)

    def parse_backup(self, text: str, user_id: int, today: date) -> dict:
        """Check EVERYTHING before touching the database. Raises BackupError
        listing all problems; otherwise returns cleaned data with model objects.

        A backup file comes from outside the app, so it is untrusted input:
        it could be damaged, edited by hand, or not a Kifaro file at all.
        Every record is rebuilt as a model and run through the SAME
        validate() rules as the forms, and every reference is checked.
        """
        errors: list[str] = []
        try:
            data = json.loads(text)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise BackupError(["This is not a valid JSON file."]) from None
        if not isinstance(data, dict) or data.get("app") != "kifaro":
            raise BackupError(["This is not a Kifaro backup file."])
        if data.get("version") != BACKUP_VERSION:
            raise BackupError([f"Unsupported backup version {data.get('version')!r}."])

        def records(key):
            value = data.get(key, [])
            if not isinstance(value, list):
                errors.append(f"'{key}' must be a list.")
                return []
            if len(value) > MAX_RECORDS:
                errors.append(f"Too many {key} (max {MAX_RECORDS:,}).")
                return []
            return [r for r in value if isinstance(r, dict)]

        def field(record, name, kind, where):
            value = record.get(name)
            if not isinstance(value, kind) or isinstance(value, bool) and kind is int:
                errors.append(f"{where}: '{name}' is missing or the wrong type.")
                return None
            return value

        def check(model, where, today_=None):
            for message in model.validate(today_).values():
                errors.append(f"{where}: {message}")

        settings = data.get("settings", {})
        income = settings.get("monthly_income_paisa") if isinstance(settings, dict) else None
        target = settings.get("savings_target_paisa", 0) if isinstance(settings, dict) else 0
        if not isinstance(income, int) or not 0 < income <= MAX_PAISA:
            errors.append("Settings: monthly income is missing or invalid.")
        if not isinstance(target, int) or target < 0:
            errors.append("Settings: savings target is invalid.")

        # Categories first, because everything else refers to them.
        categories, kinds, seen = {}, {}, set()
        for i, r in enumerate(records("categories"), 1):
            where = f"Category {i}"
            ref = field(r, "ref", int, where)
            c = Category(user_id, r.get("name") or "", r.get("kind") or "", r.get("colour") or "",
                         r.get("icon") or "", r.get("spending_type") or "flexible",
                         r.get("floor_paisa") if isinstance(r.get("floor_paisa"), int) else -1,
                         None)
            check(c, where)
            if c.name.casefold() in seen:
                errors.append(f"{where}: duplicate name “{c.name}”.")
            seen.add(c.name.casefold())
            if ref is not None:
                categories[ref] = (c, r.get("parent_ref"))
                kinds[ref] = c.kind
        if not categories:
            errors.append("The backup has no categories.")
        for ref, (c, parent_ref) in categories.items():
            if parent_ref is not None and (c.kind != "income" or kinds.get(parent_ref) != "income"):
                errors.append(f"Category “{c.name}”: invalid parent.")

        transactions = []
        for i, r in enumerate(records("transactions"), 1):
            where = f"Transaction {i}"
            ref = r.get("category_ref")
            if ref not in categories:
                errors.append(f"{where}: unknown category.")
                continue
            try:
                d = date.fromisoformat(str(r.get("txn_date")))
            except ValueError:
                errors.append(f"{where}: invalid date.")
                continue
            amount = r.get("amount_paisa")
            t = Transaction(user_id, ref, amount if isinstance(amount, int) else 0, d,
                            r.get("description") if isinstance(r.get("description"), str) else "")
            check(t, where, today)
            transactions.append(t)

        budgets = []
        for i, r in enumerate(records("budgets"), 1):
            where = f"Budget {i}"
            try:
                month = Month.from_key(str(r.get("month")))
                limits = {int(k): v for k, v in (r.get("limits") or {}).items()}
            except (ValueError, AttributeError):
                errors.append(f"{where}: invalid month or limits.")
                continue
            if any(k not in categories or kinds[k] != "expense" or not isinstance(v, int)
                   for k, v in limits.items()):
                errors.append(f"{where}: a limit refers to an unknown category.")
                continue
            b = Budget(user_id, month, r.get("total_limit_paisa") if isinstance(
                r.get("total_limit_paisa"), int) else 0, r.get("savings_target_paisa") or 0, limits)
            check(b, where)
            budgets.append(b)

        goals = []
        for i, r in enumerate(records("goals"), 1):
            where = f"Goal {i}"
            try:
                start = date.fromisoformat(str(r.get("start_date")))
                end = date.fromisoformat(r["target_date"]) if r.get("target_date") else None
            except (ValueError, TypeError):
                errors.append(f"{where}: invalid date.")
                continue
            g = SavingsGoal(user_id, r.get("name") or "", r.get("target_paisa") if isinstance(
                r.get("target_paisa"), int) else 0, start, end, r.get("already_saved_paisa") or 0,
                r.get("status") or "active")
            # A past target date is fine for an old goal, so check from its start date.
            check(g, where, start)
            goals.append(g)

        rules = []
        for i, r in enumerate(records("recurring_rules"), 1):
            where = f"Recurring payment {i}"
            ref = r.get("category_ref")
            if ref not in categories:
                errors.append(f"{where}: unknown category.")
                continue
            try:
                start = Month.from_key(str(r.get("start_month")))
                end = Month.from_key(r["end_month"]) if r.get("end_month") else None
                last = Month.from_key(r["last_generated_month"]) if r.get("last_generated_month") else None
            except (ValueError, TypeError):
                errors.append(f"{where}: invalid month.")
                continue
            rule = RecurringRule(user_id, ref, r.get("amount_paisa") if isinstance(
                r.get("amount_paisa"), int) else 0, r.get("description") or "",
                r.get("day_of_month"), start, end, last, bool(r.get("is_active", True)))
            check(rule, where)
            rules.append(rule)

        if errors:
            raise BackupError(errors)
        return {"settings": {"monthly_income_paisa": income, "savings_target_paisa": target},
                "categories": categories, "transactions": transactions,
                "budgets": budgets, "goals": goals, "rules": rules}
