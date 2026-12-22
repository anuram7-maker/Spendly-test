# Subagent Validation Report

Date: 2026-12-22
Scope: Python code (`app.py`, `database/db.py`, `database/queries.py`), templates and CSS.
Subagents validated: `spendly-feature-scout`, `spendly-rules-auditor` (both created in `.claude/agents/`).

Method: each claim was checked against the source with grep and direct reads. Runtime claims were reproduced
with a script against a temporary database, so `spendly.db` was never touched.

## 1. Baseline

| Check | Result |
|---|---|
| Test suite before changes | 205 passed, 3 xfailed (about 90 s) |
| Test suite after changes | 209 passed, 3 xfailed (about 92 s) |

## 2. Feature scout: claim validation

| Claim | Verdict | Evidence |
|---|---|---|
| Module map and line numbers | Correct | Matched against `app.py`, `db.py` and `queries.py` |
| Hardcoded secret key at `app.py:13` | Confirmed | Literal string in source |
| Add expense with a stale session returns 500 | Confirmed | Reproduced: `IntegrityError: FOREIGN KEY constraint failed`, HTTP 500. Profile returns 302 for the same case. |
| `app.py:163` raises `IndexError` for a blank name | **Refuted** | Profile for a blank-name user returned 200. `.split()` never yields empty strings. |
| `amount <= 0` re-check after rounding is redundant | **Refuted** | `0.004` passes the first check and is rejected only by the re-check (200 with the "greater than 0" message). |
| Four unreachable `abort(405)` branches | Confirmed | `app.py:40, 71, 226, 246`; routes only allow GET and POST |
| Test gaps: `/terms`, `/privacy`, `current_user`, `_validate_expense_form` direct, `_read_expense_form`, `_date_clause`, stale session | Confirmed | None of these names appear in `tests/` |
| Test `get_user_by_id` hits are the `queries.py` version | Confirmed | `tests/test_backend_connection.py:8,15` |

Accuracy: 6 of 8 claim groups fully correct; 2 incorrect.

## 3. Rules auditor: claim validation

| Claim | Verdict |
|---|---|
| f-string SQL at `db.py:22,39` | Correct. Constants only, but it breaks the rule as written. |
| Date-clause concatenation at `queries.py:42,46,66,90` | Correct. Fixed fragment, bound parameters, no injection path. |
| Reversed date range shows an error at `app.py:150` | Correct. Page returns 200 and shows the message. An existing test requires it. |
| Passwords hashed, session only, inline auth, generic login error, re-render on validation failure, helpers never raise, ₹ only, single `CATEGORIES`, two `get_user_by_id` separate | No contradiction found in the files read |

Coverage gap: the auditor did not check templates or CSS (outside the scope it was given). Checked separately:

| Rule | Result |
|---|---|
| Hardcoded `href` / `action` paths in templates | None |
| Inline hex colors in templates | None |
| Non-₹ currency in templates | None |
| Hardcoded hex in CSS outside `:root` | **Violation.** `style.css`: 3 places. `landing.css`: 27 places. (Since fixed.) |

## 4. Issues neither subagent reported

- CSRF was missing on every POST form. Reproduced: a POST to `/expenses/add` without a token returned 302.
- `GET /logout` logs the user out (302). Left as is, since specs and tests rely on it.
- `tests/test_validation_edge_cases.py` already carries three strict `xfail` known bugs:
  - `_parse_date` returns the raw unpadded string.
  - The profile transaction list is capped at 10 rows.
  - An amount of `1e308` overflows the profile totals.

## 5. Fixes applied

| Issue | Change |
|---|---|
| Hardcoded secret key | `SECRET_KEY` read from the environment; dev value remains the fallback |
| Missing CSRF | Per-session token, constant-time compare, hidden field in the 5 POST forms (login, register, add, edit, delete). Disabled under `TESTING` unless `CSRF_FORCE` is set. |
| Stale-session 500 on add | Session cleared and redirect to login |
| `password_hash` exposed to templates | `current_user` limited to `id`, `name`, `email` |
| Redundant lookup in delete | Single delete, 404 on zero rows |
| Dead `abort(405)` branches, stale comment | Removed |
| Hardcoded CSS hex | 3 tokens added to `style.css`; `--lp-*` token block added to `landing.css`. No hex remains outside `:root`. |
| f-string in `init_db` | Comment added recording the exception (DDL cannot be parameterized; `CATEGORIES` is the single source) |

A bug found while testing the fix: the first CSRF check accepted a request when both the session token and the
submitted token were empty. It now requires a non-empty session token.

New tests (4, in `tests/test_validation_edge_cases.py`): missing token rejected, valid token accepted,
wrong token rejected, stale-session add redirects to login.

## 6. Open items

- Visual check of the landing page and profile page in a browser (tokens hold the original hex values, but no
  screenshot comparison was done).
- Decide whether `/logout` should become POST-only (spec change).
- Decide whether to fix the three `xfail` bugs (requires removing their strict markers).
- Tests for `/terms` and `/privacy`, and direct tests for `_validate_expense_form` and `_date_clause`.
- Template and CSS checks were run by hand; consider extending `spendly-rules-auditor` to cover them.
- Remaining flagged-but-accepted: date-clause SQL concatenation, the reversed-range flash, inline auth checks.
- Both new agent files in `.claude/agents/` and all changes above are uncommitted.
