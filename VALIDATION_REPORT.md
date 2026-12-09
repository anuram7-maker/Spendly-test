# Spendly — Validation Report

Date: 2026-12-09 · Branch: `main` · Server: Flask 3.1.3 on `127.0.0.1:5001`

## Summary

| Area | Result |
|---|---|
| Python syntax (`app.py`, `database/*.py`) | PASS |
| Jinja templates compile (6 templates) | PASS |
| HTML tag balance (6 templates) | PASS |
| CSS brace balance (`style.css`, `landing.css`) | PASS |
| Routes respond (GET, 10 app routes + 3 static files) | PASS |
| Unknown route returns 404 | PASS |
| Form submission (`POST /login`, `/register`) | **FAIL** (405) |
| Automated tests | **NONE** (pytest collected 0 tests) |
| Database layer | **NOT IMPLEMENTED** (`database/db.py` is a stub) |

Overall: the static site and the landing-page hero render correctly. The app is
not functionally complete: it is a scaffold with no tests, no database, and no working forms.

## Details

### Passing checks
- `python -m py_compile` succeeds on all Python files.
- `/`, `/register`, `/login`, `/terms`, `/privacy` return 200 and render their templates.
- `/static/css/style.css`, `/static/css/landing.css`, `/static/js/main.js` return 200.
- Every `url_for(...)` target used in templates (`landing`, `login`, `register`, `terms`, `privacy`, `static`) exists.
- No unclosed or mismatched HTML tags; CSS braces balanced (landing 35/35, style 96/96).
- The new hero section and `landing.css` load correctly from `landing.html`.

### Issues found

| # | Severity | Issue |
|---|---|---|
| 1 | High | `login.html` and `register.html` use `method="POST"`, but `/login` and `/register` only accept GET. Submitting either form returns **405 Method Not Allowed**. (Planned for Spec 02/03.) |
| 2 | High | `database/db.py` contains only comments; `get_db`, `init_db`, `seed_db` do not exist. Nothing persists. (Spec 01.) |
| 3 | Medium | No tests exist. `pytest` and `pytest-flask` are in `requirements.txt` but unused. |
| 4 | Medium | Placeholder routes (`/logout`, `/profile`, `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete`) return plain text with 200. The delete route is a **GET** that would mutate data once implemented; it should be POST with CSRF protection. |
| 5 | Low | "See how it works" button links to `#features`, but the features section has no `id="features"`. |
| 6 | Low | Dead CSS: the old `.mock-*`, `.btn-primary`/`.btn-ghost` hero rules in `style.css` are no longer used by the hero (still used by the CTA section for `btn-primary`). |
| 7 | Low | `app.run(debug=True)` is hard-coded; fine for development, must not be used in production. |
| 8 | Info | Two virtualenvs exist in the project folder. `.venv` is git-ignored; `.venv_run` is **not** ignored (add it to `.gitignore`). |
| 9 | Info | `spendly.png` is untracked; commit or ignore it. |

### Not validated
- Visual rendering in a browser (no browser tooling used); the hero was checked against the screenshot by markup/CSS only.
- Accessibility, cross-browser behavior, and responsive breakpoints beyond reading the CSS.
- Security review (no auth, sessions, or input handling exist yet).

## Recommended next steps
1. Implement Spec 01 (database) then Spec 02/03 (register/login/logout) so the forms accept POST.
2. Add `id="features"` to the features section.
3. Add a minimal pytest suite (route status codes, 405/POST behavior) using `pytest-flask`.
4. Change delete to POST when implementing Spec 09.
