# Spec Review Report: Steps 01 and 02

Scope: `.claude/specs/01-database-setup.md` and `.claude/specs/02-registration.md`, reviewed against the requirements you supplied for each step and against the current repository state (`app.py`, `database/db.py`, `templates/register.html`, `templates/base.html`, `.gitignore`).

Not reviewed: the `Spec_*_prompt.md` files and `VALIDATION_REPORT.md` in the repo root.

## 1. Summary

| Spec | Requirement coverage | Verdict |
|---|---|---|
| 01 Database setup | All 14 requested sections present, in order, with the requested content | Compliant. A few gaps and one conflict with the repo (see 3.1). |
| 02 Registration | All requested sections present, in order, with the requested content | Compliant with the requirements as written, but the requirements themselves leave functional gaps (see 3.2). |

Highest-priority findings:
- **High:** Spec 02 flashes a success message and redirects to `/login`, but no listed file displays flashes on the login page. The success message would never be shown.
- **High:** `.gitignore` ignores `expense_tracker.db`, but Spec 01 creates `spendly.db`. The database, including the demo user and password hash, would be committed.
- **High:** Spec 02 assumes `register.html` has no form wiring and no `confirm_password` field. The repo template differs (see 4), so the "Templates" section is inaccurate and incomplete.
- **Medium:** `database/db.py` is still the original stub, although Step 01 is described as complete.

## 2. Requirements Compliance

### Spec 01

| Requirement | Status |
|---|---|
| 14 sections, numbered as listed | Met |
| No code, no prose outside sections | Met |
| Tables for schema definitions | Met |
| Checkbox list for Definition of Done, with the 8 items given | Met |
| `users` and `expenses` columns, types and constraints | Met |
| `expenses.date` YYYY-MM-DD note | Met |
| `get_db`, `init_db`, `seed_db` behavior | Met |
| Seed: demo user, 8 expenses, all 7 categories, dates in current month | Met |
| `app.py` startup wiring inside `app.app_context()` | Met |
| Files to change: `db.py` and `app.py` only; none to create | Met |

### Spec 02

| Requirement | Status |
|---|---|
| Section names exactly as listed, unnumbered, in order | Met |
| Bullet lists throughout, no tables | Met |
| Checkbox list for Definition of done, with the 7 items given | Met |
| GET and POST routes, public | Met |
| `create_user()` behavior, including `sqlite3.IntegrityError` on duplicate email | Met |
| Validation order: non-empty, passwords match, duplicate email | Met |
| Re-render on failure, redirect to `login` on success | Met |
| `abort(405)`, `secret_key`, CSS variables, `url_for()` rules | Met |

## 3. Findings

### 3.1 Spec 01: Database setup

| # | Severity | Finding | Recommendation |
|---|---|---|---|
| 1 | High | `.gitignore` lists `expense_tracker.db`. The spec's database is `spendly.db`, so it is not ignored and would be committed with seed data. | Add `spendly.db` to `.gitignore`, and add `.gitignore` to Files to Change. This conflicts with the requirement "`database/db.py` and `app.py` only", so it needs your decision. |
| 2 | Medium | `category` is declared as "must be one of the fixed list", but nothing enforces it. Section 12 lists database-level constraints and does not include category. Section 4 and Section 12 are inconsistent. | Either add a CHECK constraint on category, or state that category validation is the application's job in a later step. |
| 3 | Medium | The location of `spendly.db` is described as "project root" without saying how it is resolved. Relative paths break when Flask is started from another directory. | State that the path is resolved relative to `db.py`'s location, not the working directory. |
| 4 | Medium | The foreign key has no delete behavior (ON DELETE) defined. | Specify the intended behavior, for example restrict or cascade, before user deletion is ever built. |
| 5 | Low | Email uniqueness is case-sensitive in SQLite. `A@x.com` and `a@x.com` would both be accepted. | Either use a case-insensitive collation on email or require lower-casing at write time (also relevant to Spec 02). |
| 6 | Low | `amount` has no positivity check, and the `created_at` timestamp format is not stated. | Add `amount > 0` as a constraint or a documented later validation. State the timestamp format. |
| 7 | Low | Connection lifecycle (who closes connections) is not stated. | Add a rule that functions close the connection they open, or that callers do. |
| 8 | Low | `app.py` is told to import `get_db`, but startup does not use it. | Acceptable if it is for later steps; note the reason to avoid an unused-import cleanup removing it. |
| 9 | Info | Seed dates "across the current month" make seed data differ by run date. | Fine for development; note it if tests ever assert on exact dates. |

### 3.2 Spec 02: Registration

| # | Severity | Finding | Recommendation |
|---|---|---|---|
| 1 | High | On success the spec flashes a message and redirects to `/login`. `login.html` and `base.html` are not in Files to Change, and `base.html` has no flash rendering. The success message would not appear. | Add flash rendering to `base.html` (preferred, so all pages benefit) or to `login.html`, and add that file to Files to Change. |
| 2 | High | The spec says to add `name` attributes and change the form action, implying a bare stub. The current template already has `name` attributes and a hardcoded `action="/register"`. It has no `confirm_password` input at all, and the spec never says to add one. | Reword the Templates section to: replace the hardcoded action with `url_for('register')`, and add a `confirm_password` field. Drop the "add name attributes" line. |
| 3 | Medium | The template already has an `{% if error %}` block, which would conflict with or duplicate the new flash block. | State that the `error` variable block is replaced by the flash block. |
| 4 | Medium | The placeholder says "Min. 8 characters", but no validation enforces a minimum length. | Add a minimum-length rule to the validation order, or change the placeholder. |
| 5 | Medium | Email handling is unspecified: whitespace trimming, lower-casing, and basic format check. Combined with case-sensitive uniqueness, duplicate accounts are possible. | Add: trim all inputs, lower-case email before insert and lookup. |
| 6 | Medium | On failure the form is re-rendered, but the spec does not say to keep the entered name and email. Users would retype everything. | Add: repopulate name and email (never passwords) on re-render. |
| 7 | Medium | `create_user()` does not state that it commits the transaction or closes the connection. A missing commit means the user is silently not saved. | Add commit and connection-closing requirements to the helper. |
| 8 | Low | Flash categories (error vs success) are not specified, so styling cannot differ. | Require categories and styling via CSS variables. |
| 9 | Low | `abort(405)` is redundant when the route declares `methods=["GET", "POST"]`, since Flask returns 405 itself. | Keep as written if explicitly wanted; otherwise rely on the route's methods. |
| 10 | Low | The HTTP status on validation failure is not stated (200 vs 400). | State the chosen status. |
| 11 | Low | Not addressed: CSRF protection, and the hardcoded `secret_key`. | Acceptable for this stage; record as known follow-ups before any deployment. |

## 4. Repository State vs Spec Assumptions

| Item | Spec assumption | Actual repo state |
|---|---|---|
| `database/db.py` | Step 01 complete, functions implemented | Still the original comment-only stub |
| `app.py` | Startup wiring added by Spec 01 | No DB imports, no `secret_key`, `register()` is `GET`-only, no `flash`, `redirect` or `abort` imports |
| `templates/register.html` | No form action or method, no name attributes | Has `method="POST"`, hardcoded `action="/register"`, `name` attributes, an `error` block; missing `confirm_password` |
| `.gitignore` | Not mentioned | Ignores `expense_tracker.db`, not `spendly.db` |
| Extra routes | Not mentioned | `terms` and `privacy` routes and templates exist; unaffected by both specs |

## 5. Recommended Next Actions

- Decide whether to widen Spec 01's Files to Change to include `.gitignore` (finding 3.1 #1).
- Update Spec 02: correct the Templates section, add `confirm_password`, add the flash display on the login page, and add the email normalisation and password-length rules.
- Confirm whether Step 01 implementation has been done on another branch, since `db.py` in this working tree is a stub.
- Resolve the category enforcement question in Spec 01 before Step 07 (add expense).
