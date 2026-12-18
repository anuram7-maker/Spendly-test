# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
pip install -r requirements.txt
python app.py                              # dev server, http://localhost:5001
pytest -q                                  # full suite (60 tests)
pytest tests/test_add_expense.py -q        # one file
pytest tests/test_add_expense.py -k NAME   # one test by name substring
```

Demo login: `demo@spendly.com` / `demo123`. No linter or formatter is configured.

## Architecture

- `app.py`: all routes, expense form validation (`_validate_expense_form`), and profile date-preset helpers. Importing it runs `init_db()` and `seed_db()` on the real `spendly.db` at the repo root.
- `database/db.py`: `get_db()` (returns `sqlite3.Row` rows, enables foreign keys), schema, seeding, and user create/lookup. `CATEGORIES` lives here and is the single source for the table `CHECK` constraint, form validation, and templates.
- `database/queries.py`: expense and profile queries. Every expense query takes `user_id`, so a user can only reach their own rows; a foreign id returns 404. Date filtering goes through `_date_clause`, which applies only when both bounds are given.
- Two functions are named `get_user_by_id`. `db.py` returns the raw row (used by the `current_user` context processor and auth). `queries.py` returns a dict with `member_since` for the profile page. Don't merge them.
- Auth is `session["user_id"]`, checked inline in each protected route with a redirect to `login`. There is no decorator.
- Templates extend `templates/base.html`. Styles are in `static/css/style.css`; `landing.css` is loaded only by `landing.html`.

## Testing

`tests/conftest.py` sets `database.db.DB_PATH` to a temp file per test, seeded with the demo user, so test requests never write to `spendly.db`. Importing `app` still creates and seeds the real database once. The isolation depends on `get_db()` reading `DB_PATH` at call time, so keep it that way. Fixtures: `client`, `empty_user`, and the `login(client, ...)` helper.

## Project rules

These come from the specs and apply to all feature work:

- SQL is parameterized with `?` placeholders only. Never use f-strings or string formatting in SQL, including date bounds.
- Hash passwords with `werkzeug.security.generate_password_hash`. Never store plaintext.
- Use `flask.session` for session state; don't build a custom mechanism.
- Use `url_for()` for every internal link and form action, including ids in edit/delete routes. Never hardcode paths.
- Use CSS variables for colors. Never hardcode hex values.
- Display currency as ₹ only.
- On validation failure, re-render the form with a flashed error. Don't redirect. Login errors must not reveal which field was wrong.
- Date-preset ranges are computed in `app.py`, not in templates. Invalid or partial date filter parameters fall back to "All Time" and must never cause an error.
- Helpers must return zeros or empty lists for users with no expenses, never raise.

## Specs and context

- Feature requirements live in `.claude/specs/NN-*.md` (01–09). Read the spec for the feature you are changing, not all of them.
- `.claude/plans/` mirrors the specs and is gitignored.
- `Spec_*.md` in the repo root are the original prompts. Don't read them unless asked.
- `.claude/specs/spec-review-report.md` and `VALIDATION_REPORT.md` are audit reports, not requirements. Don't read them unless asked.
- Keep output small: use `-q` and `--tb=short` with pytest, and use `grep` or `Read` with line ranges on large files instead of reading whole files.
