from database import db, queries
from tests.conftest import login

CATS = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]
VALID = dict(amount="50.0", category="Food", date="2026-03-20", description="Lunch")


def uid():
    return db.get_user_by_email("demo@spendly.com")["id"]


def rows(user_id, desc=None):
    conn = db.get_db()
    r = conn.execute("SELECT * FROM expenses WHERE user_id = ? AND date = '2026-03-20'", (user_id,)).fetchall()
    conn.close()
    return r


# ---- insert_expense ------------------------------------------------------

def test_insert_expense(tmp_db):
    new_id = queries.insert_expense(tmp_db, 50.0, "Food", "2026-03-20", "Lunch")
    r = rows(tmp_db)
    assert len(r) == 1 and r[0]["id"] == new_id
    assert r[0]["amount"] == 50.0 and r[0]["description"] == "Lunch"


def test_insert_expense_null_description(tmp_db):
    queries.insert_expense(tmp_db, 5.0, "Other", "2026-03-20", None)
    assert rows(tmp_db)[0]["description"] is None


# ---- routes --------------------------------------------------------------

def test_get_requires_login(client):
    r = client.get("/expenses/add")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_post_requires_login(client, tmp_db):
    r = client.post("/expenses/add", data=VALID)
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert rows(tmp_db) == []


def test_get_form(client):
    login(client)
    r = client.get("/expenses/add")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert 'method="POST"' in html
    assert html.count("<option") == 7
    for c in CATS:
        assert f'<option value="{c}"' in html


def test_post_valid(client, tmp_db):
    login(client)
    r = client.post("/expenses/add", data=VALID)
    assert r.status_code == 302 and r.headers["Location"].endswith("/profile")
    r = rows(tmp_db)
    assert len(r) == 1 and r[0]["description"] == "Lunch"


def test_new_expense_shows_on_profile(client):
    login(client)
    html = client.post("/expenses/add", data={**VALID, "description": "Zebra snack"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Zebra snack" in html and "Expense added." in html


def test_post_no_description(client, tmp_db):
    login(client)
    r = client.post("/expenses/add", data={**VALID, "description": "  "})
    assert r.status_code == 302
    assert rows(tmp_db)[0]["description"] is None


def bad(client, tmp_db, **override):
    login(client)
    r = client.post("/expenses/add", data={**VALID, **override})
    assert r.status_code == 200
    assert 'class="auth-error"' in r.get_data(as_text=True)
    assert rows(tmp_db) == []
    return r.get_data(as_text=True)


def test_missing_amount(client, tmp_db):
    bad(client, tmp_db, amount="")


def test_zero_negative_nonnumeric_amount(client, tmp_db):
    for v in ["0", "-5", "abc", "nan", "inf", "0.001"]:
        bad(client, tmp_db, amount=v)


def test_invalid_category(client, tmp_db):
    bad(client, tmp_db, category="Gambling")
    bad(client, tmp_db, category="")


def test_invalid_date(client, tmp_db):
    for v in ["not-a-date", "2026-02-30", ""]:
        bad(client, tmp_db, date=v)


def test_description_too_long(client, tmp_db):
    bad(client, tmp_db, description="x" * 201)


def test_unpadded_date_is_normalised(client, tmp_db):
    login(client)
    r = client.post("/expenses/add", data={**VALID, "date": "2026-3-20"})
    assert r.status_code == 302
    assert rows(tmp_db)[0]["date"] == "2026-03-20"


def test_values_repopulated_on_error(client, tmp_db):
    html = bad(client, tmp_db, amount="abc", description="keep me", category="Bills")
    assert "keep me" in html
    assert '<option value="Bills" selected>' in html
