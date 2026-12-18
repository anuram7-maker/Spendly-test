from database import db, queries
from tests.conftest import login


def first_expense(user_id):
    return queries.get_recent_transactions(user_id)[0]


def raw(expense_id):
    conn = db.get_db()
    r = conn.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,)).fetchone()
    conn.close()
    return r


def other_user_expense():
    other = db.create_user("Other", "other@example.com", "secret123")
    return queries.insert_expense(other, 77.0, "Bills", "2026-02-02", "theirs")


DATA = dict(amount="99.0", category="Health", date="2026-04-01", description="Updated")


# ---- helpers -------------------------------------------------------------

def test_get_expense_by_id_owner(tmp_db):
    e = first_expense(tmp_db)
    got = queries.get_expense_by_id(e["id"], tmp_db)
    assert got["amount"] == e["amount"] and got["category"] == e["category"]


def test_get_expense_by_id_wrong_user(tmp_db):
    assert queries.get_expense_by_id(first_expense(tmp_db)["id"], tmp_db + 1) is None


def test_get_expense_by_id_missing(tmp_db):
    assert queries.get_expense_by_id(9999, tmp_db) is None


def test_update_expense(tmp_db):
    eid = first_expense(tmp_db)["id"]
    assert queries.update_expense(eid, tmp_db, 99.0, "Health", "2026-04-01", None) == 1
    r = raw(eid)
    assert r["amount"] == 99.0 and r["category"] == "Health" and r["description"] is None


def test_update_expense_wrong_user_unchanged(tmp_db):
    eid = first_expense(tmp_db)["id"]
    before = dict(raw(eid))
    assert queries.update_expense(eid, tmp_db + 1, 1.0, "Other", "2026-01-01", "x") == 0
    assert dict(raw(eid)) == before


def test_recent_transactions_include_id(tmp_db):
    assert all("id" in t for t in queries.get_recent_transactions(tmp_db))


# ---- routes --------------------------------------------------------------

def test_requires_login(client, tmp_db):
    eid = first_expense(tmp_db)["id"]
    for method in (client.get, client.post):
        r = method(f"/expenses/{eid}/edit")
        assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_get_prefilled(client, tmp_db):
    login(client)
    e = first_expense(tmp_db)
    r = client.get(f"/expenses/{e['id']}/edit")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert f'value="{e["amount"]:.2f}"' in html
    assert f'value="{e["date"]}"' in html
    assert f'<option value="{e["category"]}" selected>' in html
    assert html.count(" selected>") == 1 and html.count("<option") == 7
    assert e["description"] in html
    assert f'action="/expenses/{e["id"]}/edit"' in html and "Save Changes" in html


def test_other_users_and_missing_404(client, tmp_db):
    login(client)
    theirs = other_user_expense()
    for eid in (theirs, 9999):
        assert client.get(f"/expenses/{eid}/edit").status_code == 404
        assert client.post(f"/expenses/{eid}/edit", data=DATA).status_code == 404
    assert raw(theirs)["amount"] == 77.0


def test_post_valid(client, tmp_db):
    login(client)
    eid = first_expense(tmp_db)["id"]
    r = client.post(f"/expenses/{eid}/edit", data=DATA)
    assert r.status_code == 302 and r.headers["Location"].endswith("/profile")
    row = raw(eid)
    assert (row["amount"], row["category"], row["date"], row["description"]) == (
        99.0, "Health", "2026-04-01", "Updated")


def test_updated_values_on_profile(client, tmp_db):
    login(client)
    eid = first_expense(tmp_db)["id"]
    html = client.post(f"/expenses/{eid}/edit", data={**DATA, "description": "Zebra edit"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Zebra edit" in html and "Expense updated." in html and "₹99.00" in html


def test_post_no_description(client, tmp_db):
    login(client)
    eid = first_expense(tmp_db)["id"]
    r = client.post(f"/expenses/{eid}/edit", data={**DATA, "description": ""})
    assert r.status_code == 302 and raw(eid)["description"] is None


def test_validation_errors_keep_submitted_values(client, tmp_db):
    login(client)
    e = first_expense(tmp_db)
    before = dict(raw(e["id"]))
    for override in [dict(amount=""), dict(amount="0"), dict(amount="abc"),
                     dict(category="Gambling"), dict(date="nope"), dict(date="2026-02-30")]:
        r = client.post(f"/expenses/{e['id']}/edit", data={**DATA, "description": "typed", **override})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and 'class="auth-error"' in html
        assert "typed" in html
        assert dict(raw(e["id"])) == before


def test_profile_has_edit_links(client, tmp_db):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    assert "Actions" in html
    for t in queries.get_recent_transactions(tmp_db):
        assert f'href="/expenses/{t["id"]}/edit"' in html
