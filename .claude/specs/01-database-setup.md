# Spec 01: Database Setup

## 1. Overview

This step replaces the stub in `database/db.py` with a working SQLite implementation. It defines the connection helper, the schema, and a demo-data seeder.

It is the foundational step of Spendly. Nothing else can be built without persistent storage:

- Authentication (register and login) depends on the `users` table and password hashing.
- The profile page depends on stored user records.
- Expense tracking (add, edit, delete, list, summarize) depends on the `expenses` table and its link to users.

## 2. Depends on

Nothing. This is the first step and has no prerequisites.

## 3. Routes

- No new routes.
- Existing placeholder routes in `app.py` remain unchanged.

## 4. Database Schema

### Table A: `users`

| Column | SQLite Type | Constraints |
|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT |
| name | TEXT | NOT NULL |
| email | TEXT | NOT NULL, UNIQUE |
| password_hash | TEXT | NOT NULL |
| created_at | TEXT | NOT NULL, DEFAULT current timestamp |

### Table B: `expenses`

| Column | SQLite Type | Constraints |
|---|---|---|
| id | INTEGER | PRIMARY KEY AUTOINCREMENT |
| user_id | INTEGER | NOT NULL, FOREIGN KEY references users(id) |
| amount | REAL | NOT NULL |
| category | TEXT | NOT NULL (must be one of the fixed categories in Section 10) |
| date | TEXT | NOT NULL; must be in YYYY-MM-DD format |
| description | TEXT | Nullable |
| created_at | TEXT | NOT NULL, DEFAULT current timestamp |

## 5. Functions to Implement (database/db.py)

| Function | Responsibility |
|---|---|
| get_db() | Opens `spendly.db` in the project root. Sets `row_factory` to `sqlite3.Row`. Enables `PRAGMA foreign_keys = ON`. Returns the connection. |
| init_db() | Creates both tables using `CREATE TABLE IF NOT EXISTS`. Safe to call multiple times. |
| seed_db() | Checks whether the `users` table already has rows; if so, returns early. Otherwise inserts one demo user and 8 sample expenses linked to that user. |

Seed data requirements:

| Item | Requirement |
|---|---|
| Demo user name | Demo User |
| Demo user email | demo@spendly.com |
| Demo user password | demo123, stored hashed via werkzeug |
| Expense count | 8 |
| Category coverage | All 7 categories appear at least once |
| Date range | Spread across the current month |
| Ownership | All expenses linked to the demo user's id |

## 6. Changes to app.py

- Import `get_db`, `init_db`, and `seed_db` from `database.db`.
- Call `init_db()` and `seed_db()` inside `app.app_context()` on startup.
- The database must be ready before any route is served.

## 7. Files to Change

- `database/db.py`
- `app.py`

## 8. Files to Create

None.

## 9. Dependencies

- No new pip packages.
- Use `sqlite3` (standard library).
- Use `werkzeug.security` (already installed and listed in `requirements.txt`).

## 10. Categories (Fixed List)

These are the only valid values for `expenses.category`:

- Food
- Transport
- Bills
- Health
- Entertainment
- Shopping
- Other

## 11. Rules for Implementation

- No ORM and no SQLAlchemy.
- Parameterized queries only; never use string formatting in SQL.
- `PRAGMA foreign_keys = ON` on every connection.
- Store `amount` as REAL, not INTEGER.
- Hash passwords with `generate_password_hash` from `werkzeug.security`.
- `seed_db()` must be idempotent (safe to call multiple times).
- Dates must always be YYYY-MM-DD.

## 12. Expected Behavior

### Function behavior

| Function | Expected behavior when called correctly |
|---|---|
| get_db() | Returns an open connection to `spendly.db` in the project root. Rows are accessible by column name. Foreign key enforcement is active on the connection. |
| init_db() | After the first call, `spendly.db` exists with both tables. Subsequent calls change nothing and raise no errors. |
| seed_db() | On an empty database, creates the demo user and 8 expenses. On a populated database, makes no changes. |

### Database-level constraints

| Constraint | Enforcement |
|---|---|
| Unique email | Two users cannot share an email. |
| Required fields | NOT NULL columns reject missing values. |
| Foreign key | Every `expenses.user_id` must reference an existing `users.id`. |
| Auto-generated ids | `id` values are assigned automatically and never reused. |
| Default timestamps | `created_at` is populated automatically when not supplied. |

## 13. Error Handling Expectations

| Scenario | Expected result |
|---|---|
| Insert a user with a duplicate email | UNIQUE constraint failure raised |
| Insert an expense with a non-existent `user_id` | Foreign key constraint failure raised |
| Invalid or malformed queries | Clear errors raised and not swallowed, so they are easy to debug |

## 14. Definition of Done

- [ ] Database file created on app startup
- [ ] Both tables exist with correct schema and constraints
- [ ] Demo user exists with hashed password
- [ ] 8 sample expenses exist across all 7 categories
- [ ] No duplicate seed data on repeated runs
- [ ] App starts without errors
- [ ] Foreign key enforcement works
- [ ] All queries use parameterized SQL
