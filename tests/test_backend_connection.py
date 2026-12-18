from database import db, queries
from tests.conftest import login


# ---- unit tests ---------------------------------------------------------

def test_get_user_by_id_valid(tmp_db):
    u = queries.get_user_by_id(tmp_db)
    assert u["name"] == "Demo User"
    assert u["email"] == "demo@spendly.com"
    assert len(u["member_since"].split()) == 2 and u["member_since"].split()[1].isdigit()


def test_get_user_by_id_missing(tmp_db):
    assert queries.get_user_by_id(9999) is None


def test_summary_stats_with_expenses(tmp_db):
    s = queries.get_summary_stats(tmp_db)
    assert s["total_spent"] == 346.24
    assert s["transaction_count"] == 8
    assert s["top_category"] == "Bills"


def test_summary_stats_empty(empty_user):
    assert queries.get_summary_stats(empty_user) == {
        "total_spent": 0, "transaction_count": 0, "top_category": "—"}


def test_recent_transactions_order(tmp_db):
    t = queries.get_recent_transactions(tmp_db)
    assert len(t) == 8
    assert all(set(x) == {"id", "date", "description", "category", "amount"} for x in t)
    dates = [x["date"] for x in t]
    assert dates == sorted(dates, reverse=True)


def test_recent_transactions_empty(empty_user):
    assert queries.get_recent_transactions(empty_user) == []


def test_category_breakdown(tmp_db):
    b = queries.get_category_breakdown(tmp_db)
    assert len(b) == 7
    amounts = [c["amount"] for c in b]
    assert amounts == sorted(amounts, reverse=True)
    assert all(isinstance(c["pct"], int) for c in b)
    assert sum(c["pct"] for c in b) == 100


def test_category_breakdown_empty(empty_user):
    assert queries.get_category_breakdown(empty_user) == []


# ---- route tests --------------------------------------------------------

def test_profile_requires_login(client):
    r = client.get("/profile")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_profile_seed_user(client):
    login(client)
    r = client.get("/profile")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "Demo User" in html and "demo@spendly.com" in html
    assert "₹" in html and "$" not in html and "£" not in html
    assert "₹346.24" in html
    assert 'stat-value">8<' in html
    assert 'stat-value">Bills<' in html
    for cat in ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]:
        assert f'badge badge-{cat.lower()}">{cat}' in html
    dates = [d for d in __import__("re").findall(r"<td>(\d{4}-\d{2}-\d{2})</td>", html)]
    assert len(dates) == 8 and dates == sorted(dates, reverse=True)
    assert html.count("<progress") == 7


def test_profile_new_user_empty(client, empty_user):
    login(client, "new@example.com", "secret123")
    r = client.get("/profile")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "₹0.00" in html
    assert 'stat-value">0<' in html
    assert "<progress" not in html
