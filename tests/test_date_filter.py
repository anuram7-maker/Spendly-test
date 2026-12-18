from datetime import date

import app as app_module
from database import db, queries
from tests.conftest import login


def add(user_id, amount, category, day, desc="x"):
    conn = db.get_db()
    conn.execute(
        "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?,?,?,?,?)",
        (user_id, amount, category, day, desc),
    )
    conn.commit()
    conn.close()


def make_user(email="f@example.com"):
    uid = db.create_user("Filter User", email, "secret123")
    add(uid, 10.0, "Food", "2026-01-10")
    add(uid, 20.0, "Bills", "2026-02-15")
    add(uid, 30.0, "Food", "2026-03-20")
    return uid


# ---- helpers -------------------------------------------------------------

def test_no_filter_matches_unfiltered(tmp_db):
    uid = make_user()
    assert queries.get_summary_stats(uid, None, None) == queries.get_summary_stats(uid)
    assert len(queries.get_recent_transactions(uid, date_from=None, date_to=None)) == 3


def test_filter_inclusive_bounds(tmp_db):
    uid = make_user()
    s = queries.get_summary_stats(uid, "2026-01-10", "2026-02-15")
    assert s == {"total_spent": 30.0, "transaction_count": 2, "top_category": "Bills"}
    t = queries.get_recent_transactions(uid, date_from="2026-01-10", date_to="2026-02-15")
    assert [x["date"] for x in t] == ["2026-02-15", "2026-01-10"]
    b = queries.get_category_breakdown(uid, "2026-01-10", "2026-02-15")
    assert sum(c["pct"] for c in b) == 100 and len(b) == 2


def test_filter_empty_range(tmp_db):
    uid = make_user()
    assert queries.get_summary_stats(uid, "2030-01-01", "2030-12-31") == {
        "total_spent": 0, "transaction_count": 0, "top_category": "—"}
    assert queries.get_recent_transactions(uid, date_from="2030-01-01", date_to="2030-12-31") == []
    assert queries.get_category_breakdown(uid, "2030-01-01", "2030-12-31") == []


def test_filter_is_parameterised(tmp_db):
    make_user()
    other = db.create_user("Other", "other@example.com", "secret123")
    payload = "x' OR 1=1 --"
    # If the bound were interpolated into SQL, other users' rows would leak in.
    assert queries.get_summary_stats(other, payload, "z")["transaction_count"] == 0
    assert queries.get_recent_transactions(other, date_from=payload, date_to="z") == []
    assert queries.get_category_breakdown(other, payload, "z") == []


# ---- route ---------------------------------------------------------------

def get(client, **params):
    return client.get("/profile", query_string=params).get_data(as_text=True)


def test_custom_range(client):
    login(client)
    uid = db.get_user_by_email("demo@spendly.com")["id"]
    add(uid, 5.0, "Other", "2020-05-05", "old")
    html = get(client, date_from="2020-05-01", date_to="2020-05-31")
    assert "old" in html and "₹5.00" in html and 'stat-value">1<' in html
    assert 'filter-input active' in html


def test_empty_range_shows_zeros(client):
    login(client)
    html = get(client, date_from="1999-01-01", date_to="1999-01-31")
    assert "₹0.00" in html and 'stat-value">0<' in html and "<progress" not in html


def test_unfiltered_default_and_all_time_active(client):
    login(client)
    html = get(client)
    assert "₹346.24" in html
    assert 'href="/profile" class="filter-btn active">All Time' in html


def test_reversed_range_flashes_and_unfiltered(client):
    login(client)
    html = get(client, date_from="2026-12-31", date_to="2026-01-01")
    assert "Start date must be before end date." in html
    assert "₹346.24" in html


def test_malformed_and_partial_fall_back(client):
    login(client)
    for params in [dict(date_from="not-a-date", date_to="2026-12-31"),
                   dict(date_from="2026-01-01"), dict(date_to="garbage")]:
        r = client.get("/profile", query_string=params)
        assert r.status_code == 200
        assert "₹346.24" in r.get_data(as_text=True)


def test_this_month_preset(client):
    login(client)
    today = date.today()
    html = get(client)
    assert f"date_from={today.replace(day=1).isoformat()}" in html
    start = today.replace(day=1).isoformat()
    end = app_module._preset_ranges(today)[0][2]
    html = get(client, date_from=start, date_to=end)
    assert 'filter-btn active">This Month' in html
    assert "₹346.24" in html  # seed data is dated in the current month


def test_months_ago_clamps():
    assert app_module._months_ago(date(2026, 5, 31), 3) == date(2026, 2, 28)
    assert app_module._months_ago(date(2026, 1, 15), 3) == date(2025, 10, 15)
    assert app_module._months_ago(date(2026, 8, 31), 6) == date(2026, 2, 28)
