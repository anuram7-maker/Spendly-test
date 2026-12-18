---
name: spendly-code-review
description: Reviews Spendly (Flask + Jinja2 + SQLite expense tracker) code changes for correctness bugs and violations of the project's rules in CLAUDE.md. Use whenever the user asks to review, check, audit, or sanity-check a diff, branch, PR, file, or feature in this repo, or asks "is this ready", "any issues with this", or "review my changes".
---

# Spendly Code Review

Review changed code for real problems: bugs, security holes, and breaks of the project rules. Do not nitpick style; there is no linter or formatter configured.

## 1. Scope the review

- Default target: the working-tree diff (`git diff` plus `git diff --cached`, and untracked files under `app.py`, `database/`, `templates/`, `static/`, `tests/`). If the user names a branch, PR, or file, use that.
- Read the changed code in full where context matters. Use `grep` or line-range reads on large files such as `app.py` and `static/css/style.css`.
- If the change implements a feature, read only the matching spec in `.claude/specs/NN-*.md`. Do not read `Spec_*.md`, `spec-review-report.md`, or `VALIDATION_REPORT.md` unless asked.

## 2. Check the project rules (from CLAUDE.md)

Treat any violation as a finding. Each rule below names what to look for.

**SQL and data access**
- All SQL uses `?` placeholders. Flag any f-string, `%`, `.format()`, or `+` concatenation that builds SQL, including date bounds.
- Every expense query takes `user_id`. Flag any query that reads or writes expenses without scoping to the session user, since that lets users reach each other's rows. A foreign id must return 404.
- Date filtering goes through `_date_clause`, which applies only when both bounds are given.
- `get_db()` must still read `DB_PATH` at call time, or test isolation breaks.
- `CATEGORIES` in `database/db.py` is the single source. Flag hardcoded category lists in templates or validation.

**Auth and sessions**
- Auth is `session["user_id"]`, checked inline in each protected route with a redirect to `login`. Flag any protected route missing the check.
- Use `flask.session` only. Flag custom session mechanisms.
- Passwords use `werkzeug.security.generate_password_hash` and its check counterpart. Flag any plaintext storage or comparison.
- Login errors must not reveal which field was wrong.

**Validation and forms**
- On validation failure, re-render the form with a flashed error. Flag any redirect on validation failure.
- Expense validation lives in `_validate_expense_form`. Flag new validation bypassing it.
- Invalid or partial date filter parameters fall back to "All Time" and must never raise.

**Helpers and data shape**
- Helpers in `database/queries.py` return zeros or empty lists for users with no expenses. Flag any that can raise or return `None` for a user with no data.
- Two functions are named `get_user_by_id`. `db.py` returns the raw row; `queries.py` returns a dict with `member_since`. Flag any merge or confusion between them.

**Templates and frontend**
- Every internal link and form action uses `url_for()`, including ids in edit and delete routes. Flag hardcoded paths.
- Colors use CSS variables from `:root` in `static/css/style.css`. Flag hardcoded hex values in CSS or templates.
- Currency displays as ₹ only. Flag `$`, `€`, or other symbols.
- Date-preset ranges are computed in `app.py`, not in templates. Flag date logic in Jinja.
- `landing.css` loads only on `landing.html`. Flag it being included elsewhere.
- Templates extend `templates/base.html`.

## 3. Check for correctness bugs

Look for these regardless of the rules:
- Off-by-one or wrong-type comparisons, especially amounts (use numeric types, not strings) and dates.
- Missing `None` or empty-input handling on request args and form fields.
- Unhandled exceptions on user input that should return a flashed error or 404 instead of a 500.
- Commits without rollback on error, and connections not closed.
- Foreign-key assumptions: `get_db()` enables foreign keys, so a delete that breaks a reference must be handled.
- Write routes that accept GET, or destructive actions reachable by a plain link.

## 4. Check the tests

- Feature changes should come with tests in `tests/`. Flag missing coverage for new routes, validation branches, and the user-isolation path (another user's id must 404).
- Tests must not write to the real `spendly.db`. They rely on the `client`, `empty_user`, and `login(client, ...)` fixtures from `tests/conftest.py`.
- If you can run them, run `pytest -q --tb=short` (or `pytest tests/<file>.py -q --tb=short` for a narrower target). Report the real output, pass or fail.

## 5. Verify before reporting

For each candidate finding:
- Re-read the surrounding code to confirm the problem is real and not already handled.
- Make sure it is in the changed code or directly caused by it. Pre-existing issues go in a separate short section, labeled as pre-existing.
- Drop anything you cannot explain concretely.

## 6. Report

Lead with the verdict: **blocking issues**, **should fix**, or **looks good**. Then list findings ranked by severity:

- `file_path:line_number`: one-sentence statement of the defect.
  - *Why it matters:* the concrete failure, such as "user 2 can read user 1's expenses by changing the id in `/expenses/<id>`."
  - *Fix:* the smallest change that resolves it.

Keep the report short. If nothing survives verification, say so plainly and name what you checked. Do not pad with style notes or praise.

If the user asks you to fix findings, make the fixes, rerun the tests, and report the test output.
