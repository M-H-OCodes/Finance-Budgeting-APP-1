-- =====================================================================
-- Kifaro database schema (SQLite)
-- All money is stored as INTEGER paisa (Rs 1 = 100 paisa) so that sums
-- are exact. All dates are ISO text (YYYY-MM-DD), which sorts correctly
-- as text, so ORDER BY txn_date and BETWEEN work without conversion.
-- =====================================================================

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- USERS: one row per account. Passwords are only ever stored as a
-- salted hash (werkzeug), never as plain text.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    username             TEXT    NOT NULL UNIQUE COLLATE NOCASE
                                 CHECK (length(username) BETWEEN 3 AND 30),
    password_hash        TEXT    NOT NULL,
    monthly_income_paisa INTEGER NOT NULL DEFAULT 0
                                 CHECK (monthly_income_paisa BETWEEN 0 AND 1000000000),
    savings_target_paisa INTEGER NOT NULL DEFAULT 0
                                 CHECK (savings_target_paisa >= 0),
    theme                TEXT    NOT NULL DEFAULT 'system'
                                 CHECK (theme IN ('light', 'dark', 'system')),
    created_at           TEXT    NOT NULL
);

-- ---------------------------------------------------------------------
-- CATEGORIES: predefined + custom, for expenses and income.
-- spending_type answers "can this be cut?":
--   fixed     = set amount you must pay (hostel fee, gym membership)
--   essential = needed, can be reduced a little (food, fuel)
--   flexible  = can be cut freely (entertainment)
-- parent_id gives ONE level of nesting for income only:
--   "Other income" > "Tutoring". It is a self-referencing foreign key.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name          TEXT    NOT NULL COLLATE NOCASE
                          CHECK (length(trim(name)) BETWEEN 1 AND 30),
    kind          TEXT    NOT NULL CHECK (kind IN ('expense', 'income')),
    colour        TEXT    NOT NULL
                          CHECK (length(colour) = 7 AND substr(colour, 1, 1) = '#'),
    icon          TEXT    NOT NULL,
    spending_type TEXT    NOT NULL DEFAULT 'flexible'
                          CHECK (spending_type IN ('fixed', 'essential', 'flexible')),
    floor_paisa   INTEGER NOT NULL DEFAULT 0 CHECK (floor_paisa >= 0),
    -- No ON DELETE action (= NO ACTION): a parent with sub-sources cannot
    -- be deleted. NO ACTION is checked at the end of the statement, so
    -- deleting a whole user (which cascades) still works.
    parent_id     INTEGER REFERENCES categories(id),
    is_default    INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    -- Case-insensitive because the column is COLLATE NOCASE:
    -- "Food" and "food" count as the same name for one user (SC2).
    UNIQUE (user_id, name)
);

-- ---------------------------------------------------------------------
-- RECURRING_RULES: created now so TRANSACTIONS can reference it;
-- the generator is built in a later milestone (E2).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recurring_rules (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id              INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id          INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    amount_paisa         INTEGER NOT NULL CHECK (amount_paisa BETWEEN 1 AND 1000000000),
    description          TEXT    NOT NULL CHECK (length(trim(description)) BETWEEN 1 AND 100),
    day_of_month         INTEGER NOT NULL CHECK (day_of_month BETWEEN 1 AND 31),
    start_month          TEXT    NOT NULL,
    end_month            TEXT,
    last_generated_month TEXT,
    is_active            INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

-- ---------------------------------------------------------------------
-- TRANSACTIONS: every income or expense. There is deliberately no
-- "kind" column: income/expense comes from the category (via JOIN),
-- so the two can never disagree (third normal form).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transactions (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id           INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    -- NO ACTION: a category that still has transactions cannot be deleted;
    -- the app moves them to another category first (SC2).
    category_id       INTEGER NOT NULL REFERENCES categories(id),
    recurring_rule_id INTEGER REFERENCES recurring_rules(id) ON DELETE SET NULL,
    amount_paisa      INTEGER NOT NULL CHECK (amount_paisa BETWEEN 1 AND 1000000000),
    txn_date          TEXT    NOT NULL CHECK (txn_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    description       TEXT    NOT NULL CHECK (length(trim(description)) BETWEEN 1 AND 100),
    client_uuid       TEXT UNIQUE,
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL
);

-- Most queries ask for "this user, this month" or "this user, this
-- category", so these composite indexes match them exactly.
CREATE INDEX IF NOT EXISTS idx_txn_user_date     ON transactions (user_id, txn_date);
CREATE INDEX IF NOT EXISTS idx_txn_user_category ON transactions (user_id, category_id);

-- ---------------------------------------------------------------------
-- BUDGETS + BUDGET_LIMITS: one budget per user per month, with one
-- optional limit per expense category.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS budgets (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id              INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    month                TEXT    NOT NULL CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    total_limit_paisa    INTEGER NOT NULL CHECK (total_limit_paisa BETWEEN 1 AND 1000000000),
    savings_target_paisa INTEGER NOT NULL DEFAULT 0 CHECK (savings_target_paisa >= 0),
    UNIQUE (user_id, month)
);

CREATE TABLE IF NOT EXISTS budget_limits (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    budget_id   INTEGER NOT NULL REFERENCES budgets(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    limit_paisa INTEGER NOT NULL CHECK (limit_paisa BETWEEN 0 AND 1000000000),
    UNIQUE (budget_id, category_id)
);

-- ---------------------------------------------------------------------
-- SAVINGS_GOALS: used from Milestone 5. target_date is optional
-- because a goal can be "as soon as possible".
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS savings_goals (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name                TEXT    NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 50),
    target_paisa        INTEGER NOT NULL CHECK (target_paisa > 0),
    already_saved_paisa INTEGER NOT NULL DEFAULT 0 CHECK (already_saved_paisa >= 0),
    start_date          TEXT    NOT NULL,
    target_date         TEXT CHECK (target_date IS NULL OR target_date > start_date),
    status              TEXT    NOT NULL DEFAULT 'active'
                                CHECK (status IN ('active', 'achieved', 'archived'))
);

-- ---------------------------------------------------------------------
-- ALERTS: one row each time a category crosses 25/50/75/100 %.
-- The UNIQUE constraint is what guarantees "never the same alert
-- twice in one month" (SC6): the database refuses a duplicate.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alerts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id  INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    month        TEXT    NOT NULL,
    threshold    INTEGER NOT NULL CHECK (threshold IN (25, 50, 75, 100)),
    spent_paisa  INTEGER NOT NULL,
    limit_paisa  INTEGER NOT NULL,
    is_read      INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at   TEXT    NOT NULL,
    UNIQUE (user_id, category_id, month, threshold)
);

-- ---------------------------------------------------------------------
-- VIEW: monthly totals per category. Dashboard, budgets, history and
-- charts all read from this one definition of "how much was spent".
-- ---------------------------------------------------------------------
CREATE VIEW IF NOT EXISTS v_monthly_category_totals AS
SELECT t.user_id                AS user_id,
       substr(t.txn_date, 1, 7) AS month,
       c.id                     AS category_id,
       c.kind                   AS kind,
       SUM(t.amount_paisa)      AS total_paisa,
       COUNT(*)                 AS txn_count
FROM transactions AS t
JOIN categories   AS c ON c.id = t.category_id
GROUP BY t.user_id, substr(t.txn_date, 1, 7), c.id;
