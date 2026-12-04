"""Demo data (E9): three past months + this month of realistic hostel-student
spending in PKR, for the video and for testing.

Run:   python seed_demo.py            (log in as  demo / demo1234)
       python seed_demo.py --today 2026-12-20   (pretend it is another day)

It deletes and recreates ONLY the "demo" account. A fixed random seed means
the data is the same every time, so screenshots and tests are repeatable.
"""
import argparse
import random
from datetime import date, datetime, timedelta, timezone

import db
from config import Config
from models.budget import Budget
from models.category import Category
from models.month import Month
from models.recurring_rule import RecurringRule
from models.savings_goal import SavingsGoal
from models.transaction import Transaction
from models.user import User
from repositories import (AlertRepository, BudgetRepository, CategoryRepository, GoalRepository,
                          RecurringRuleRepository, TransactionRepository, UserRepository)
from services.alert_engine import AlertEngine
from services.goal_tracker import GoalTracker
from services.recurring_generator import RecurringGenerator

RS = 100  # paisa per rupee

LIMITS = {"Hostel Room Fee": 8000, "Food": 12000, "Transport/Fuel": 5000, "Education": 2500,
          "Vehicle Maintenance": 2000, "Gym": 2500, "Personal Care": 1500,
          "Entertainment": 2500, "Miscellaneous": 1000}
PROFILE = {  # Tailor answers: (type, floor or usual amount in Rs)
    "Hostel Room Fee": ("fixed", 8000), "Gym": ("fixed", 2500), "Food": ("essential", 8000),
    "Transport/Fuel": ("essential", 3000), "Education": ("essential", 1000),
    "Vehicle Maintenance": ("essential", 0), "Personal Care": ("flexible", 500),
    "Entertainment": ("flexible", 0), "Miscellaneous": ("flexible", 0)}


def month_of(today: date, back: int) -> Month:
    return GoalTracker.add_months(Month.from_date(today), -back)


def spending(rng: random.Random, month: Month, last_day: int, heavy: bool, splurge: bool = False):
    """(category, Rs, day, description) for one month up to last_day.
    `splurge` makes the current month expensive so the video can show the
    over-budget alerts and the savings suggestions."""
    out = []
    if splurge:
        out += [("Entertainment", 1600, 1, "Concert tickets"), ("Food", 700, 2, "Birthday dinner")]
    for day in range(1, last_day + 1):
        out.append(("Food", rng.choice([200, 250, 280, 300]), day, "Mess / canteen"))
        if rng.random() < (0.22 if heavy else 0.12):
            out.append(("Food", rng.choice([400, 600, 850, 1000]), day,
                        rng.choice(["Biryani with friends", "Pizza night", "Chai and samosas", "Groceries"])))
        if day % 7 == 3:
            out.append(("Transport/Fuel", rng.choice([1100, 1200, 1400]), day, "Petrol"))
        if day % 6 == 0 and rng.random() < (0.75 if heavy else 0.4):
            out.append(("Entertainment", rng.choice([400, 600, 900, 1200]), day,
                        rng.choice(["Cinema", "Cricket ground fee", "Gaming cafe", "Outing"])))
        if day % 10 == 4:
            out.append(("Personal Care", rng.choice([250, 350, 450]), day,
                        rng.choice(["Haircut", "Shampoo and toiletries", "Laundry"])))
        if rng.random() < 0.06:
            out.append(("Education", rng.choice([400, 900, 1800]), day,
                        rng.choice(["Photocopies of notes", "Anatomy atlas", "Lab coat"])))
        if rng.random() < 0.05:
            out.append(("Miscellaneous", rng.choice([200, 350, 500]), day,
                        rng.choice(["Mobile top-up", "Gift", "Stationery"])))
    if rng.random() < 0.7 and last_day >= 18:
        out.append(("Vehicle Maintenance", rng.choice([1500, 2200, 3500]), 18,
                    rng.choice(["Bike tuning", "Oil change", "Tyre puncture"])))
    return out


def main(today: date) -> None:
    conn = db.connect(Config.DATABASE)
    db.init_schema(conn)
    users = UserRepository(conn)
    old = users.get_by_username("demo")
    if old:
        users.delete(old.id)

    user = User("demo", monthly_income_paisa=40_000 * RS, savings_target_paisa=5_000 * RS)
    user.set_password("demo1234")
    uid = users.add(user)
    categories = CategoryRepository(conn)
    categories.seed_defaults(uid)
    cats = {c.name: c for c in categories.list_for_user(uid)}
    for name, (kind, amount) in PROFILE.items():
        categories.update_spending_profile(uid, cats[name].id, kind, amount * RS)
    parent = cats["Other income"]
    tutoring_id = categories.add(Category(uid, "Tutoring", "income", "#0E7490", "teach", parent_id=parent.id))

    rng = random.Random(2026)
    txns, budgets = TransactionRepository(conn), BudgetRepository(conn)
    start = month_of(today, 3)

    # Recurring payments: stipend, hostel fee and gym fee are created by the
    # SAME catch-up algorithm the app uses (E2), not typed in here.
    rules = RecurringRuleRepository(conn)
    for cat, amount, day, text in (("Stipend", 40_000, 1, "Monthly stipend"),
                                   ("Hostel Room Fee", 8000, 1, "Hostel room fee"),
                                   ("Gym", 2500, 5, "Gym membership")):
        rules.add(RecurringRule(uid, cats[cat].id, amount * RS, text, day, start))
    for rule, month, txn in RecurringGenerator().due(rules.list_for_user(uid), today):
        txns.add(txn)
        rules.mark_generated(rule.id, month)

    for back in (3, 2, 1, 0):
        month = month_of(today, back)
        last_day = today.day if back == 0 else month.days
        heavy = back in (1, 0)                         # spending creeps up recently
        for name, rupees, day, text in spending(rng, month, last_day, heavy, splurge=back == 0):
            if day > last_day:
                continue
            txns.add(Transaction(uid, cats[name].id, rupees * RS,
                                 date(month.year, month.month, day), text))
        if back in (3, 1):
            txns.add(Transaction(uid, tutoring_id, 6000 * RS, date(month.year, month.month, 20),
                                 "Tutoring a FSc student"))
        budgets.save(Budget(uid, month, 35_000 * RS, 5_000 * RS,
                            {cats[n].id: v * RS for n, v in LIMITS.items()}))
        # Alerts for the month, exactly as the app would create them.
        engine, alert_repo = AlertEngine(), AlertRepository(conn)
        fixed = {c.id: c.floor_paisa for c in categories.list_for_user(uid, "expense")
                 if c.spending_type == "fixed"}
        names = {c.id: c.name for c in cats.values()}
        for alert in engine.check(uid, month.key, budgets.get_for_month(uid, month).category_limits,
                                  txns.spend_by_category(uid, month),
                                  alert_repo.fired_keys(uid, month.key), names, fixed):
            if back > 0:
                alert.mark_read()                       # old months: already seen
            alert_repo.insert_if_new(alert)

    GoalRepository(conn).add(SavingsGoal(uid, "Emergency fund", 200_000 * RS,
                                         start.first_day, None, 15_000 * RS))
    conn.close()
    print(f"Demo account ready: demo / demo1234  ({start.label} to {Month.from_date(today).label})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--today", help="YYYY-MM-DD (default: today in Pakistan)")
    args = parser.parse_args()
    pk_today = datetime.now(timezone(timedelta(hours=Config.APP_UTC_OFFSET_HOURS))).date()
    main(date.fromisoformat(args.today) if args.today else pk_today)
