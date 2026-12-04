"""Data-access classes. This package (plus schema.sql) is the ONLY place
where SQL is written. Every query uses ? placeholders, never string
formatting, so user input can never change the meaning of a query
(this is what prevents SQL injection)."""
from repositories.alert_repository import AlertRepository
from repositories.backup_repository import BackupRepository
from repositories.budget_repository import BudgetRepository
from repositories.category_repository import CategoryRepository
from repositories.goal_repository import GoalRepository
from repositories.recurring_rule_repository import RecurringRuleRepository
from repositories.transaction_repository import TransactionRepository
from repositories.user_repository import UserRepository

__all__ = ["AlertRepository", "BackupRepository", "BudgetRepository", "CategoryRepository", "GoalRepository",
           "RecurringRuleRepository", "TransactionRepository", "UserRepository"]
