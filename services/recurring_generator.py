"""Creates the transactions for repeating payments (E2).

The free host has no scheduled tasks, so instead of a timer this uses a
"catch-up" algorithm that runs whenever the user opens the app: it creates
every payment that has fallen due since the rule last ran.
"""
from datetime import date

from models.month import Month
from models.recurring_rule import RecurringRule
from models.transaction import Transaction


class RecurringGenerator:
    """Works out which recurring payments are due. Pure logic: the caller
    saves the transactions and the rule's new last_generated_month."""

    def due(self, rules: list[RecurringRule], today: date) -> list[tuple[RecurringRule, Month, Transaction]]:
        """Every (rule, month, transaction) that should exist by today.

        Pseudocode:
            FOR each active rule:
                m <- month after last_generated (or the start month)
                WHILE m <= this month AND the rule still runs in m:
                    IF its payment date in m is after today: stop
                    create the transaction for m
                    m <- next month
        Running it twice creates nothing new, because last_generated_month
        moves forward each time (the algorithm is idempotent).
        """
        current = Month.from_date(today)
        result = []
        for rule in rules:
            if not rule.is_active:
                continue
            m = rule.last_generated_month.next() if rule.last_generated_month else rule.start_month
            while m <= current and rule.occurs_in(m):
                payment_date = rule.date_in(m)
                if payment_date > today:
                    break
                txn = Transaction(rule.user_id, rule.category_id, rule.amount_paisa,
                                  payment_date, rule.description, recurring_rule_id=rule.id)
                result.append((rule, m, txn))
                m = m.next()
        return result

    @staticmethod
    def upcoming_this_month(rules: list[RecurringRule], today: date,
                            skip_categories: set[int] = frozenset()) -> int:
        """Total of payments still to come later this month (used by the
        weighted forecast as "known payments")."""
        current = Month.from_date(today)
        total = 0
        for rule in rules:
            if rule.category_id in skip_categories or rule.category_kind == "income":
                continue
            already = rule.last_generated_month is not None and rule.last_generated_month >= current
            if rule.occurs_in(current) and not already and rule.date_in(current) > today:
                total += rule.amount_paisa
        return total
