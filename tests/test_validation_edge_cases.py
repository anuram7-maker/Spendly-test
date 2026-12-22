"""Edge cases for add/edit expense validation, plus known-bug (xfail) profile tests.

NOTE ON MESSAGES: specs 07 and 08 only say "an error message" is shown, so the
exact wording is not specified. The expected fragments live in MSG below (matched
case-insensitively against the text of the `auth-error` element). If the app's
wording differs, adjust MSG in one place.
"""
import html as htmllib
import re
from datetime import date, timedelta

import pytest

from database import db, queries
from tests.conftest import login

TODAY = date.today()
TODAY_S = TODAY.isoformat()

MSG = {
    "amount": "amount",                     # UNVERIFIED wording fragment
    "amount_positive": "greater than 0",    # UNVERIFIED wording fragment
    "category": "category",                 # UNVERIFIED wording fragment
    "date": "date",                         # UNVERIFIED wording fragment
    "description": "200",                # UNVERIFIED: must mention the 200 limit
}

VALID = dict(amount="12.50", category="Food", date=TODAY_S, description="ok")


def error_text(page):
    m = re.search(r'class="auth-error"[^>]*>(.*?)</', page, re.S)
    assert m, "expected an element with class auth-error in the page"
    return htmllib.unescape(m.group(1)).strip().lower()


def expense_rows(user_id):
    conn = db.get_db()
    r = conn.execute("SELECT * FROM expenses WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    conn.close()
    return r


@pytest.fixture(params=["add", "edit"])
def submit(request, client, tmp_db):
    """Return post(**override) -> response, for either the add or edit form."""
    login(client)
    target = queries.get_recent_transactions(tmp_db)[0]["id"]

    def post(**override):
        data = {**VALID, **override}
        if request.param == "add":
            return client.post("/expenses/add", data=data)
        return client.post(f"/expenses/{target}/edit", data=data)

    post.mode = request.param
    post.target = target
    post.user = tmp_db
    return post


def snapshot(post):
    return [dict(r) for r in expense_rows(post.user)]


class TestRejectedInputs:
    @pytest.mark.parametrize("amount,fragment_key", [
        ("0.004", "amount"),
        ("0.0049", "amount"),
        ("nan", "amount"),
        ("NaN", "amount"),
        ("inf", "amount"),
        ("-inf", "amount"),
        ("Infinity", "amount"),
        ("0", "amount"),
        ("-1", "amount"),
        ("abc", "amount"),
        ("", "amount"),
    ])
    def test_bad_amount_rejected_with_amount_error(self, submit, amount, fragment_key):
        before = snapshot(submit)
        r = submit(amount=amount)
        assert r.status_code == 200, f"amount {amount!r} must re-render the form"
        assert MSG[fragment_key] in error_text(r.get_data(as_text=True))
        assert snapshot(submit) == before, "rejected input must not change the DB"

    @pytest.mark.parametrize("category", ["food", "FOOD", "fOOd", "Gambling", "", " Food"])
    def test_bad_category_rejected_with_category_error(self, submit, category):
        before = snapshot(submit)
        r = submit(category=category)
        assert r.status_code == 200
        assert MSG["category"] in error_text(r.get_data(as_text=True))
        assert snapshot(submit) == before

    def test_lowercase_food_specifically_rejected(self, submit):
        r = submit(category="food")
        assert r.status_code == 200
        assert MSG["category"] in error_text(r.get_data(as_text=True))

    def test_description_of_201_chars_rejected(self, submit):
        before = snapshot(submit)
        r = submit(description="x" * 201)
        assert r.status_code == 200
        assert MSG["description"] in error_text(r.get_data(as_text=True))
        assert snapshot(submit) == before

    @pytest.mark.parametrize("bad_date", ["", "not-a-date", "2026-02-30", "2026-13-01", "01/02/2026"])
    def test_bad_date_rejected(self, submit, bad_date):
        before = snapshot(submit)
        r = submit(date=bad_date)
        assert r.status_code == 200
        assert MSG["date"] in error_text(r.get_data(as_text=True))
        assert snapshot(submit) == before


class TestAcceptedBoundaries:
    def test_description_of_exactly_200_chars_accepted(self, submit):
        r = submit(description="y" * 200)
        assert r.status_code == 302, "200 characters is within the limit"
        stored = [x for x in expense_rows(submit.user) if x["description"] == "y" * 200]
        assert len(stored) == 1

    def test_description_is_stripped_before_length_check(self, submit):
        r = submit(description="  " + "z" * 200 + "  ")
        assert r.status_code == 302
        assert any(x["description"] == "z" * 200 for x in expense_rows(submit.user))

    def test_whitespace_only_description_stored_as_null(self, submit):
        r = submit(description="   ", amount="3.21")
        assert r.status_code == 302
        match = [x for x in expense_rows(submit.user) if x["amount"] == 3.21]
        assert match and all(x["description"] is None for x in match)

    @pytest.mark.parametrize("category", ["Food", "Transport", "Bills", "Health",
                                          "Entertainment", "Shopping", "Other"])
    def test_every_exact_category_accepted(self, submit, category):
        assert submit(category=category).status_code == 302

    def test_smallest_valid_amount_accepted(self, submit):
        r = submit(amount="0.01", description="penny")
        assert r.status_code == 302
        assert any(x["amount"] == 0.01 for x in expense_rows(submit.user))

    def test_amount_10_005_is_stored_rounded_to_two_decimals(self, submit):
        r = submit(amount="10.005", description="half-cent")
        assert r.status_code == 302
        row = [x for x in expense_rows(submit.user) if x["description"] == "half-cent"][0]
        cents = row["amount"] * 100
        assert abs(cents - round(cents)) < 1e-6, f"stored {row['amount']} is not 2-decimal"
        assert 10.00 <= row["amount"] <= 10.01

    def test_amount_rounding_up_case(self, submit):
        r = submit(amount="2.678", description="round-up")
        assert r.status_code == 302
        row = [x for x in expense_rows(submit.user) if x["description"] == "round-up"][0]
        assert row["amount"] == 2.68

    def test_unpadded_date_normalised(self, submit):
        d = date(TODAY.year, 3, 5)
        r = submit(date=f"{d.year}-{d.month}-{d.day}", description="unpadded")
        assert r.status_code == 302
        row = [x for x in expense_rows(submit.user) if x["description"] == "unpadded"][0]
        assert row["date"] == d.isoformat()


# ---- Profile date filter and list behaviour (known bugs are xfail strict) ----

def add_expense(user_id, amount, day, desc, category="Food"):
    return queries.insert_expense(user_id, amount, category, day.isoformat(), desc)


@pytest.fixture
def filter_user(client, empty_user):
    """A fresh user with one recent and one old expense, logged in."""
    add_expense(empty_user, 11.0, TODAY, "RECENT-ITEM")
    add_expense(empty_user, 22.0, TODAY - timedelta(days=800), "ANCIENT-ITEM")
    login(client, "new@example.com", "secret123")
    return empty_user


def test_padded_filter_excluding_everything_shows_empty(client, filter_user):
    far = TODAY - timedelta(days=4000)
    r = client.get("/profile", query_string={"date_from": far.isoformat(),
                                             "date_to": (far + timedelta(days=30)).isoformat()})
    page = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "RECENT-ITEM" not in page and "ANCIENT-ITEM" not in page


@pytest.mark.xfail(strict=True, reason="_parse_date returns the raw unpadded string")
def test_unpadded_dates_fall_back_to_all_time(client, filter_user):
    r = client.get("/profile?date_from=2026-1-1&date_to=2026-1-31")
    page = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "RECENT-ITEM" in page and "ANCIENT-ITEM" in page, "expected All Time fallback"


@pytest.mark.xfail(strict=True, reason="profile transaction list is capped at 10 rows")
def test_more_than_ten_expenses_all_reachable_for_edit_and_delete(client, empty_user):
    ids = [add_expense(empty_user, 1.0 + i, TODAY - timedelta(days=i), f"bulk-{i}") for i in range(13)]
    login(client, "new@example.com", "secret123")
    page = client.get("/profile").get_data(as_text=True)
    for eid in ids:
        assert f"/expenses/{eid}/edit" in page, f"expense {eid} has no edit link on the profile"
        assert f"/expenses/{eid}/delete" in page, f"expense {eid} has no delete action on the profile"


@pytest.mark.xfail(strict=True, reason="amount 1e308 overflows the profile totals (sum becomes inf)")
def test_huge_amount_rejected_or_profile_still_renders(client, empty_user):
    login(client, "new@example.com", "secret123")
    r = client.post("/expenses/add", data={**VALID, "amount": "1e308", "description": "huge"})
    if r.status_code == 200:
        assert "amount" in error_text(r.get_data(as_text=True))
        return
    assert r.status_code == 302
    # Accepted: the profile must still render sensibly with a second huge value.
    client.post("/expenses/add", data={**VALID, "amount": "1e308", "description": "huge2"})
    page = client.get("/profile")
    assert page.status_code == 200
    assert "₹inf" not in page.get_data(as_text=True).lower()


# ---- CSRF, stale session, secret key (added with the review fixes) ----

import app as _app_module  # noqa: E402


@pytest.fixture()
def csrf_client(client):
    _app_module.app.config["CSRF_FORCE"] = True
    yield client
    _app_module.app.config.pop("CSRF_FORCE", None)


def test_post_without_csrf_token_is_rejected(csrf_client):
    assert csrf_client.post("/login", data={"email": "demo@spendly.com", "password": "demo123"}).status_code == 400


def test_post_with_valid_csrf_token_is_accepted(csrf_client):
    html = csrf_client.get("/login").get_data(as_text=True)
    token = html.split('name="csrf_token" value="')[1].split('"')[0]
    r = csrf_client.post("/login", data={"email": "demo@spendly.com", "password": "demo123", "csrf_token": token})
    assert r.status_code == 302


def test_post_with_wrong_csrf_token_is_rejected(csrf_client):
    csrf_client.get("/login")
    assert csrf_client.post("/login", data={"email": "x", "password": "y", "csrf_token": "bad"}).status_code == 400


def test_add_expense_with_stale_session_redirects_to_login(client):
    with client.session_transaction() as s:
        s["user_id"] = 9999
    r = client.post("/expenses/add", data={"amount": "5", "category": "Food", "date": "2025-01-01"})
    assert r.status_code == 302 and "/login" in r.headers["Location"]
