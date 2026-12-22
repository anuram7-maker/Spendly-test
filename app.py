import calendar
import hmac
import math
import os
import secrets
import sqlite3
from datetime import date, datetime

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import queries
from database.db import CATEGORIES, create_user, get_db, get_user_by_email, get_user_by_id, init_db, seed_db

app = Flask(__name__)
# Set SECRET_KEY in the environment for any real deployment; the fallback is for local dev only.
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

with app.app_context():
    init_db()
    seed_db()


def _csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


@app.before_request
def _check_csrf():
    """Reject POSTs without the session's CSRF token. Off under TESTING unless CSRF_FORCE is set."""
    if request.method != "POST":
        return
    if app.config.get("TESTING") and not app.config.get("CSRF_FORCE"):
        return
    expected = session.get("csrf_token")
    sent = request.form.get("csrf_token", "")
    if not expected or not hmac.compare_digest(sent, expected):
        abort(400)


@app.context_processor
def inject_current_user():
    user_id = session.get("user_id")
    user = get_user_by_id(user_id) if user_id else None
    # Expose only what templates need, never the password hash.
    current = {"id": user["id"], "name": user["name"], "email": user["email"]} if user else None
    return {"current_user": current, "csrf_token": _csrf_token}


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm_password", "")

    error = None
    if not (name and email and password and confirm):
        error = "All fields are required."
    elif password != confirm:
        error = "Passwords do not match."
    else:
        try:
            create_user(name, email, password)
        except sqlite3.IntegrityError:
            error = "Email already registered."

    if error:
        flash(error, "error")
        return render_template("register.html", name=name, email=email)

    flash("Account created. Please sign in.", "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    user = get_user_by_email(email) if email else None
    if user is None or not check_password_hash(user["password_hash"], password):
        flash("Invalid email or password.", "error")
        return render_template("login.html", email=email)

    session.clear()
    session["user_id"] = user["id"]
    return redirect(url_for("landing"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Session and profile                                                 #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))


def _parse_date(value):
    """Return value if it is a valid YYYY-MM-DD string, else None."""
    if not value:
        return None
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return None
    return value


def _months_ago(d, months):
    """Same day-of-month `months` months earlier (clamped to month length)."""
    index = d.year * 12 + (d.month - 1) - months
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def _preset_ranges(today):
    """Ordered (label, date_from, date_to) presets; None bounds mean All Time."""
    month_end = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1])
    return [
        ("This Month", today.replace(day=1).isoformat(), month_end.isoformat()),
        ("Last 3 Months", _months_ago(today, 3).isoformat(), today.isoformat()),
        ("Last 6 Months", _months_ago(today, 6).isoformat(), today.isoformat()),
        ("All Time", None, None),
    ]


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]
    user = queries.get_user_by_id(user_id)
    if user is None:  # stale session (user no longer exists)
        session.clear()
        return redirect(url_for("login"))

    date_from = _parse_date(request.args.get("date_from"))
    date_to = _parse_date(request.args.get("date_to"))
    if date_from and date_to and date_from > date_to:
        flash("Start date must be before end date.", "error")
        date_from = date_to = None
    if not (date_from and date_to):  # a filter needs both valid bounds
        date_from = date_to = None

    presets = []
    preset_active = False
    for label, start, end in _preset_ranges(date.today()):
        active = (start, end) == (date_from, date_to)
        preset_active = preset_active or active
        url = url_for("profile", date_from=start, date_to=end) if start else url_for("profile")
        presets.append({"label": label, "url": url, "active": active})

    user["initials"] = "".join(w[0] for w in user["name"].split()[:2]).upper()
    return render_template(
        "profile.html",
        user=user,
        stats=queries.get_summary_stats(user_id, date_from, date_to),
        expenses=queries.get_recent_transactions(user_id, date_from=date_from, date_to=date_to),
        categories=queries.get_category_breakdown(user_id, date_from, date_to),
        date_from=date_from,
        date_to=date_to,
        presets=presets,
        custom_active=bool(date_from and date_to) and not preset_active,
    )


def _validate_expense_form(form):
    """Validate the expense form dict. Returns (error, cleaned_values)."""
    try:
        amount = float(form["amount"])
        if not math.isfinite(amount) or amount <= 0:
            raise ValueError
        amount = round(amount, 2)
        if amount <= 0:
            raise ValueError
    except ValueError:
        return "Amount must be a number greater than 0.", None

    if form["category"] not in CATEGORIES:
        return "Please choose a valid category.", None

    try:
        expense_date = datetime.strptime(form["date"], "%Y-%m-%d").date().isoformat()
    except ValueError:
        return "Please enter a valid date.", None

    if len(form["description"]) > 200:
        return "Description must be 200 characters or fewer.", None

    return None, {
        "amount": amount,
        "category": form["category"],
        "date": expense_date,
        "description": form["description"] or None,
    }


def _read_expense_form():
    return {
        "amount": request.form.get("amount", "").strip(),
        "category": request.form.get("category", ""),
        "date": request.form.get("date", "").strip(),
        "description": request.form.get("description", "").strip(),
    }


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    if request.method == "GET":
        return render_template(
            "add_expense.html", categories=CATEGORIES, form={"date": date.today().isoformat()}
        )

    form = _read_expense_form()
    error, clean = _validate_expense_form(form)
    if error:
        flash(error, "error")
        return render_template("add_expense.html", categories=CATEGORIES, form=form)

    if get_user_by_id(session["user_id"]) is None:  # stale session (user no longer exists)
        session.clear()
        return redirect(url_for("login"))

    queries.insert_expense(
        session["user_id"], clean["amount"], clean["category"], clean["date"], clean["description"]
    )
    flash("Expense added.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]
    expense = queries.get_expense_by_id(id, user_id)
    if expense is None:
        abort(404)

    if request.method == "GET":
        form = {
            "amount": f"{expense['amount']:.2f}",
            "category": expense["category"],
            "date": expense["date"],
            "description": expense["description"] or "",
        }
        return render_template("edit_expense.html", categories=CATEGORIES, form=form, expense_id=id)

    form = _read_expense_form()
    error, clean = _validate_expense_form(form)
    if error:
        flash(error, "error")
        return render_template("edit_expense.html", categories=CATEGORIES, form=form, expense_id=id)

    changed = queries.update_expense(
        id, user_id, clean["amount"], clean["category"], clean["date"], clean["description"]
    )
    if not changed:  # expense disappeared between load and save
        abort(404)
    flash("Expense updated.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]
    if not queries.delete_expense(id, user_id):  # not found, or not this user's expense
        abort(404)
    flash("Expense deleted.", "success")
    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)
