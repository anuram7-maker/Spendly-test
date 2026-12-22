# Spendly Python Code Analysis Report

Date: 2026-12-22
Scope: `app.py`, `database/db.py`, `database/queries.py`, plus templates, CSS and tests where a rule or behavior depends on them.
Inputs: a feature-scout brief, a rules-audit pass, and a manual read of all three Python files. Every finding below was checked against the code, and runtime claims were reproduced against a temporary database.
See `subagent-validation-report.md` in this folder for how each subagent claim held up.

## 1. Summary

| Area | Before | After |
|---|---|---|
| Tests | 205 passed, 3 xfailed | 209 passed, 3 xfailed |
| Security findings | 4 | 0 open (one accepted, see section 3) |
| Project-rule violations | 2 clear, 2 judgment calls | 0 clear, 2 judgment calls accepted |
| Dead code | 4 branches, 1 stale comment | removed |

Overall: the code is small, consistent and well tested. Authorization is sound, since every expense query takes `user_id` and a foreign id returns 404. SQL is parameterized except for one constant-driven DDL string. The significant issues were configuration and request-forgery protection, not logic.

## 2. Module overview

| File | Role |
|---|---|
| `app.py` | Routes, expense validation, date-preset helpers, CSRF check, current-user context |
| `database/db.py` | Connection, schema, seeding, user create/lookup, `CATEGORIES` |
| `database/queries.py` | Per-user expense and profile queries, `_date_clause` |

Two functions share the name `get_user_by_id`: `db.py` returns the raw row for auth and the context processor, and `queries.py` returns a dict with `member_since` for the profile page. They are intentionally separate.

## 3. Findings

### Security

| # | Finding | Evidence | Status |
|---|---|---|---|
| S1 | Hardcoded session secret key | Literal string in `app.py` | Fixed: read from `SECRET_KEY`, dev fallback kept |
| S2 | No CSRF protection on any POST form | A POST to `/expenses/add` with no token returned 302 | Fixed: per-session token on all 5 POST forms |
| S3 | Full user row, including `password_hash`, passed to every template | Context processor returned the raw row | Fixed: only `id`, `name`, `email` exposed |
| S4 | `GET /logout` logs the user out | Reproduced (302) | Accepted: specs and tests rely on it |

### Correctness

| # | Finding | Evidence | Status |
|---|---|---|---|
| C1 | Adding an expense with a stale session returns 500 | Reproduced: foreign key `IntegrityError`, HTTP 500 | Fixed: session cleared, redirect to login |
| C2 | `_parse_date` returns the raw unpadded string (for example `2025-1-5`), which can filter wrongly | Existing strict `xfail` test | Open |
| C3 | Profile transaction list capped at 10 rows, including with a date filter | Existing strict `xfail` test | Open |
| C4 | Amount `1e308` overflows the profile totals | Existing strict `xfail` test | Open |
| C5 | `created_at[:10]` parsing in `queries.get_user_by_id` assumes the default timestamp format | Code read | Accepted: default format is set by the schema |

### Project rules (CLAUDE.md)

| # | Finding | Status |
|---|---|---|
| R1 | f-string builds the category CHECK list in `init_db` | Accepted with a comment: DDL cannot take bound parameters, and `CATEGORIES` is the single source |
| R2 | `_date_clause` fragment concatenated into SQL at four call sites | Accepted: fixed fragment, bounds are bound parameters |
| R3 | Reversed date range flashes "Start date must be before end date." | Accepted: an existing test requires it, and the page still renders and falls back to All Time |
| R4 | Hardcoded hex in CSS outside `:root` (3 in `style.css`, 27 in `landing.css`) | Fixed: moved to tokens, none remain |

### Maintainability and efficiency

| # | Finding | Status |
|---|---|---|
| M1 | Four unreachable `abort(405)` branches | Removed |
| M2 | Stale "students will implement" comment | Replaced |
| M3 | Delete did a lookup and then a delete | Now a single delete that checks the row count |
| M4 | The profile page looks up the same user twice (context processor and route) | Open, minor |
| M5 | Auth check repeated in four routes | Accepted: CLAUDE.md specifies inline checks, no decorator |
| M6 | Register catches only `IntegrityError` | Open, minor |

## 4. Rules verified clean

Passwords hashed with `generate_password_hash`; session state via `flask.session` only; inline auth with no decorator; generic login error; validation failures re-render with a flashed error and do not redirect; helpers return zeros or empty lists and never raise; ₹ only; no hardcoded `href` or `action` paths in templates; no inline hex colors in templates; preset date ranges computed in `app.py`.

## 5. Test coverage gaps

Not referenced by any test: `/terms` and `/privacy`, `inject_current_user` / `current_user`, `_validate_expense_form` called directly (it is covered through the routes), `_read_expense_form`, `_date_clause` called directly. The stale-session case for add is now covered; the stale-session case for the profile route has no dedicated test.

## 6. Recommended next steps

1. Fix C2, C3 and C4 and remove their strict `xfail` markers (C2 is the most likely to affect real users).
2. Add tests for `/terms`, `/privacy`, and direct tests for `_validate_expense_form` and `_date_clause`.
3. Decide whether to make `/logout` POST-only (this changes the spec and its tests).
4. Do a visual check of the landing and profile pages, since the CSS colors were moved to tokens without a screenshot comparison.
5. Extend `spendly-rules-auditor` to cover template and CSS rules, which it skipped when run on Python files only.
6. Consider speeding up the 90-second suite. It was not profiled during this work.

## 7. Limits of this analysis

- No browser or visual testing was done.
- Runtime reproductions used a temporary database. The real `spendly.db` was not modified.
- Nothing is committed, including the two new agent files in `.claude/agents/`.
