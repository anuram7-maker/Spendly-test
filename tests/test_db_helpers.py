"""database/db.py helpers and schema constraints (spec 01, 02, 03)."""
import sqlite3

import pytest
from werkzeug.security import check_password_hash

from database import db

CATS = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]


def scalar(sql, params=()):
    conn = db.get_db()
    try:
        return conn.execute(sql, params).fetchone()[0]
    finally:
        conn.close()


def insert_expense_raw(user_id, category="Food", amount=1.0, date="2026-01-01"):
    conn = db.get_db()
    try:
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?,?,?,?,?)",
            (user_id, amount, category, date, "x"),
        )
        conn.commit()
    finally:
        conn.close()


class TestCreateUser:
    def test_returns_new_integer_id_and_row_exists(self, tmp_db):
        new_id = db.create_user("Ann", "ann@example.com", "pw-ann")
        assert isinstance(new_id, int)
        assert scalar("SELECT email FROM users WHERE id = ?", (new_id,)) == "ann@example.com"

    def test_ids_are_distinct_for_distinct_users(self, tmp_db):
        a = db.create_user("A", "a@example.com", "pw")
        b = db.create_user("B", "b@example.com", "pw")
        assert a != b

    def test_password_is_hashed(self, tmp_db):
        new_id = db.create_user("Ann", "ann@example.com", "pw-ann")
        stored = scalar("SELECT password_hash FROM users WHERE id = ?", (new_id,))
        assert stored != "pw-ann"
        assert check_password_hash(stored, "pw-ann")
        assert not check_password_hash(stored, "other")

    def test_duplicate_email_raises_integrity_error(self, tmp_db):
        db.create_user("Ann", "ann@example.com", "pw")
        with pytest.raises(sqlite3.IntegrityError):
            db.create_user("Ann2", "ann@example.com", "pw2")

    def test_duplicate_of_seed_user_raises(self, tmp_db):
        with pytest.raises(sqlite3.IntegrityError):
            db.create_user("Dup", "demo@spendly.com", "pw")

    def test_created_at_default_populated(self, tmp_db):
        new_id = db.create_user("Ann", "ann@example.com", "pw")
        assert scalar("SELECT created_at FROM users WHERE id = ?", (new_id,))

    def test_sql_metacharacters_in_name_stored_literally(self, tmp_db):
        name = "Robert'); DROP TABLE users;--"
        new_id = db.create_user(name, "bobby@example.com", "pw")
        assert scalar("SELECT name FROM users WHERE id = ?", (new_id,)) == name


class TestGetUserByEmail:
    def test_returns_row_accessible_by_column_name(self, tmp_db):
        u = db.get_user_by_email("demo@spendly.com")
        assert u["id"] == tmp_db
        assert u["email"] == "demo@spendly.com"
        assert u["name"] == "Demo User"
        assert check_password_hash(u["password_hash"], "demo123")

    def test_unknown_email_returns_none(self, tmp_db):
        assert db.get_user_by_email("ghost@example.com") is None

    def test_returns_the_matching_user_among_several(self, tmp_db):
        other = db.create_user("Other", "other@example.com", "pw")
        assert db.get_user_by_email("other@example.com")["id"] == other
        assert db.get_user_by_email("demo@spendly.com")["id"] == tmp_db

    def test_injection_string_matches_nothing(self, tmp_db):
        assert db.get_user_by_email("' OR '1'='1") is None


class TestInitAndSeed:
    def test_init_db_is_idempotent(self, tmp_db):
        users_before = scalar("SELECT COUNT(*) FROM users")
        expenses_before = scalar("SELECT COUNT(*) FROM expenses")
        db.init_db()
        db.init_db()
        assert scalar("SELECT COUNT(*) FROM users") == users_before
        assert scalar("SELECT COUNT(*) FROM expenses") == expenses_before

    def test_tables_exist_after_init(self, tmp_db):
        names = {r[0] for r in db.get_db().execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}
        assert {"users", "expenses"} <= names

    def test_seed_db_is_idempotent(self, tmp_db):
        db.seed_db()
        db.seed_db()
        assert scalar("SELECT COUNT(*) FROM users WHERE email = ?", ("demo@spendly.com",)) == 1
        assert scalar("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (tmp_db,)) == 8

    def test_seed_covers_all_categories(self, tmp_db):
        conn = db.get_db()
        got = {r[0] for r in conn.execute("SELECT DISTINCT category FROM expenses WHERE user_id = ?", (tmp_db,))}
        conn.close()
        assert got == set(CATS)

    def test_categories_constant_matches_spec(self, tmp_db):
        assert list(db.CATEGORIES) == CATS


class TestConstraints:
    def test_foreign_keys_pragma_enabled(self, tmp_db):
        conn = db.get_db()
        try:
            assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        finally:
            conn.close()

    def test_rows_support_column_name_access(self, tmp_db):
        conn = db.get_db()
        try:
            assert isinstance(conn.execute("SELECT 1 AS one").fetchone(), sqlite3.Row)
        finally:
            conn.close()

    def test_expense_with_nonexistent_user_rejected(self, tmp_db):
        missing = scalar("SELECT MAX(id) FROM users") + 1000
        with pytest.raises(sqlite3.IntegrityError):
            insert_expense_raw(missing)
        assert scalar("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (missing,)) == 0

    def test_expense_with_real_second_user_accepted(self, tmp_db):
        other = db.create_user("Other", "other@example.com", "pw")
        insert_expense_raw(other)
        assert scalar("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (other,)) == 1

    @pytest.mark.parametrize("bad", ["food", "FOOD", "Gambling", "", "Food "])
    def test_invalid_category_rejected_by_check_constraint(self, tmp_db, bad):
        with pytest.raises(sqlite3.IntegrityError):
            insert_expense_raw(tmp_db, category=bad)

    @pytest.mark.parametrize("cat", CATS)
    def test_every_valid_category_accepted(self, tmp_db, cat):
        before = scalar("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (tmp_db,))
        insert_expense_raw(tmp_db, category=cat)
        assert scalar("SELECT COUNT(*) FROM expenses WHERE user_id = ?", (tmp_db,)) == before + 1

    def test_null_required_columns_rejected(self, tmp_db):
        conn = db.get_db()
        try:
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO expenses (user_id, amount, category, date) VALUES (?,?,?,?)",
                             (tmp_db, None, "Food", "2026-01-01"))
        finally:
            conn.close()

    def test_expense_created_at_default_populated(self, tmp_db):
        insert_expense_raw(tmp_db)
        assert scalar("SELECT created_at FROM expenses ORDER BY id DESC LIMIT 1")
