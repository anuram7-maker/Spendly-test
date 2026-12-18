from database import db, queries
from tests.conftest import login


def ids(user_id):
    return [t["id"] for t in queries.get_recent_transactions(user_id)]


def exists(expense_id):
    conn = db.get_db()
    r = conn.execute("SELECT 1 FROM expenses WHERE id = ?", (expense_id,)).fetchone()
    conn.close()
    return r is not None


def other_user_expense():
    other = db.create_user("Other", "other@example.com", "secret123")
    return queries.insert_expense(other, 77.0, "Bills", "2026-02-02", "theirs")


# ---- helper --------------------------------------------------------------

def test_delete_expense_owner(tmp_db):
    eid = ids(tmp_db)[0]
    assert queries.delete_expense(eid, tmp_db) == 1
    assert not exists(eid)
    assert len(ids(tmp_db)) == 7


def test_delete_expense_wrong_user(tmp_db):
    eid = ids(tmp_db)[0]
    assert queries.delete_expense(eid, tmp_db + 1) == 0
    assert exists(eid)


def test_delete_expense_missing(tmp_db):
    assert queries.delete_expense(9999, tmp_db) == 0
    assert len(ids(tmp_db)) == 8


# ---- routes --------------------------------------------------------------

def test_requires_login(client, tmp_db):
    eid = ids(tmp_db)[0]
    r = client.post(f"/expenses/{eid}/delete")
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert exists(eid)


def test_delete_own(client, tmp_db):
    login(client)
    eid = ids(tmp_db)[0]
    r = client.post(f"/expenses/{eid}/delete")
    assert r.status_code == 302 and r.headers["Location"].endswith("/profile")
    assert not exists(eid)
    assert len(ids(tmp_db)) == 7  # only that row removed
    html = client.get("/profile").get_data(as_text=True)
    assert f"/expenses/{eid}/edit" not in html and "Expense deleted." in html


def test_delete_other_users_404(client, tmp_db):
    login(client)
    theirs = other_user_expense()
    assert client.post(f"/expenses/{theirs}/delete").status_code == 404
    assert exists(theirs)


def test_delete_missing_404(client, tmp_db):
    login(client)
    assert client.post("/expenses/9999/delete").status_code == 404


def test_get_is_405(client, tmp_db):
    eid = ids(tmp_db)[0]
    assert client.get(f"/expenses/{eid}/delete").status_code == 405
    login(client)
    assert client.get(f"/expenses/{eid}/delete").status_code == 405
    assert exists(eid)


def test_profile_rows_have_edit_and_delete(client, tmp_db):
    login(client)
    html = client.get("/profile").get_data(as_text=True)
    for eid in ids(tmp_db):
        assert f'href="/expenses/{eid}/edit"' in html
        assert f'action="/expenses/{eid}/delete"' in html
    assert html.count('class="btn-delete"') == 8
    assert "confirm('Delete this expense?')" in html
