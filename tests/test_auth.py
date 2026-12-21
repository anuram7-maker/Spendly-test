"""Registration, login, logout and auth guards (specs 02 and 03)."""
import pytest

from database import db
from tests.conftest import login

GENERIC_LOGIN_ERROR = "Invalid email or password."


def reg(client, **override):
    data = dict(name="Reg User", email="reg@example.com", password="pw12345", confirm_password="pw12345")
    data.update(override)
    return client.post("/register", data=data)


def user_count():
    conn = db.get_db()
    n = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return n


class TestRegistration:
    def test_get_register_renders_form(self, client):
        r = client.get("/register")
        html = r.get_data(as_text=True)
        assert r.status_code == 200
        for field in ("name", "email", "password", "confirm_password"):
            assert f'name="{field}"' in html, f"missing input {field}"

    def test_success_redirects_to_login_and_creates_user(self, client):
        before = user_count()
        r = reg(client)
        assert r.status_code == 302
        assert r.headers["Location"].endswith("/login"), r.headers["Location"]
        assert user_count() == before + 1
        assert db.get_user_by_email("reg@example.com") is not None

    def test_success_lands_on_login_form_when_followed(self, client):
        r = client.post("/register", data=dict(name="Reg User", email="reg@example.com",
                                               password="pw12345", confirm_password="pw12345"),
                        follow_redirects=True)
        assert r.status_code == 200
        assert 'name="email"' in r.get_data(as_text=True), "expected the login form after registering"

    def test_duplicate_email_rejected(self, client):
        reg(client)
        before = user_count()
        r = reg(client, name="Someone Else")
        assert r.status_code == 200, "validation failure must re-render, not redirect"
        assert "Email already registered" in r.get_data(as_text=True)
        assert user_count() == before

    def test_duplicate_email_differing_only_in_case_rejected(self, client):
        reg(client, email="case@example.com")
        before = user_count()
        r = reg(client, email="CASE@example.com")
        assert r.status_code == 200
        assert "Email already registered" in r.get_data(as_text=True)
        assert user_count() == before

    def test_mismatched_passwords_rejected(self, client):
        before = user_count()
        r = reg(client, confirm_password="different")
        assert r.status_code == 200
        assert "Passwords do not match" in r.get_data(as_text=True)
        assert user_count() == before
        assert db.get_user_by_email("reg@example.com") is None

    @pytest.mark.parametrize("field", ["name", "email", "password", "confirm_password"])
    def test_empty_field_rejected(self, client, field):
        before = user_count()
        r = reg(client, **{field: ""})
        assert r.status_code == 200, f"empty {field} must re-render the form"
        assert user_count() == before, f"empty {field} must not create a user"

    def test_password_stored_hashed_not_plaintext(self, client):
        reg(client, password="plain-secret-1", confirm_password="plain-secret-1")
        stored = db.get_user_by_email("reg@example.com")["password_hash"]
        assert stored != "plain-secret-1"
        assert "plain-secret-1" not in stored
        from werkzeug.security import check_password_hash
        assert check_password_hash(stored, "plain-secret-1")

    def test_email_normalised_to_lowercase(self, client):
        r = reg(client, email="MiXeD@Example.COM")
        assert r.status_code == 302
        user = db.get_user_by_email("mixed@example.com")
        assert user is not None, "email should be stored lowercase"
        assert user["email"] == "mixed@example.com"

    def test_can_log_in_after_registering_with_mixed_case_email(self, client):
        reg(client, email="Login.Case@Example.com")
        r = login(client, "login.case@example.com", "pw12345")
        assert r.status_code == 302

    def test_sql_injection_in_email_is_harmless(self, client):
        before = user_count()
        reg(client, email="x'); DROP TABLE users;--@example.com")
        assert user_count() >= before  # table still exists and is queryable


class TestLoginLogout:
    def test_get_login_renders_form(self, client):
        r = client.get("/login")
        html = r.get_data(as_text=True)
        assert r.status_code == 200
        assert 'name="email"' in html and 'name="password"' in html

    def test_successful_login_sets_session_and_redirects_to_landing(self, client, tmp_db):
        r = login(client)
        assert r.status_code == 302
        assert "/login" not in r.headers["Location"], "should redirect to the landing page"
        with client.session_transaction() as s:
            assert s.get("user_id") == tmp_db
            assert isinstance(s["user_id"], int)

    def test_wrong_password_shows_generic_error_and_no_session(self, client):
        r = login(client, password="wrong-password")
        assert r.status_code == 200
        assert GENERIC_LOGIN_ERROR in r.get_data(as_text=True)
        with client.session_transaction() as s:
            assert "user_id" not in s

    def test_unknown_email_shows_generic_error_and_no_session(self, client):
        r = login(client, email="nobody@example.com", password="whatever")
        assert r.status_code == 200
        assert GENERIC_LOGIN_ERROR in r.get_data(as_text=True)
        with client.session_transaction() as s:
            assert "user_id" not in s

    def test_wrong_password_and_unknown_email_give_identical_error(self, client):
        wrong_pw = login(client, password="wrong-password").get_data(as_text=True)
        unknown = login(client, email="nobody@example.com", password="wrong-password").get_data(as_text=True)
        assert GENERIC_LOGIN_ERROR in wrong_pw and GENERIC_LOGIN_ERROR in unknown
        # Nothing in either page may hint at which field was wrong.
        for html in (wrong_pw, unknown):
            lowered = html.lower()
            for hint in ("wrong password", "incorrect password", "email not found",
                         "no account", "not registered", "unknown email", "user not found"):
                assert hint not in lowered, f"login error leaks detail: {hint!r}"

    def test_login_with_other_users_password_fails(self, client):
        db.create_user("Second", "second@example.com", "second-pass")
        r = login(client, email="second@example.com", password="demo123")
        assert r.status_code == 200
        assert GENERIC_LOGIN_ERROR in r.get_data(as_text=True)

    def test_second_user_logs_in_with_own_id(self, client):
        second = db.create_user("Second", "second@example.com", "second-pass")
        r = login(client, email="second@example.com", password="second-pass")
        assert r.status_code == 302
        with client.session_transaction() as s:
            assert s["user_id"] == second

    @pytest.mark.parametrize("email,password", [("", ""), ("demo@spendly.com", ""), ("", "demo123")])
    def test_empty_credentials_do_not_log_in(self, client, email, password):
        r = login(client, email=email, password=password)
        assert r.status_code == 200
        with client.session_transaction() as s:
            assert "user_id" not in s

    def test_sql_injection_login_fails(self, client):
        r = login(client, email="' OR 1=1 --", password="x")
        assert r.status_code == 200
        with client.session_transaction() as s:
            assert "user_id" not in s

    def test_logout_clears_session_and_redirects_to_landing(self, client):
        login(client)
        r = client.get("/logout")
        assert r.status_code == 302
        assert "/logout" not in r.headers["Location"]
        with client.session_transaction() as s:
            assert "user_id" not in s

    def test_logout_when_not_logged_in_still_redirects(self, client):
        r = client.get("/logout")
        assert r.status_code == 302

    def test_protected_page_unreachable_after_logout(self, client):
        login(client)
        assert client.get("/profile").status_code == 200
        client.get("/logout")
        r = client.get("/profile")
        assert r.status_code == 302 and "/login" in r.headers["Location"]


class TestProtectedRoutesRedirectToLogin:
    @pytest.mark.parametrize("method,path", [
        ("get", "/profile"),
        ("get", "/expenses/add"),
        ("post", "/expenses/add"),
        ("get", "/expenses/1/edit"),
        ("post", "/expenses/1/edit"),
        ("post", "/expenses/1/delete"),
    ])
    def test_logged_out_redirects_to_login(self, client, method, path):
        r = getattr(client, method)(path)
        assert r.status_code == 302, f"{method.upper()} {path} should redirect"
        assert "/login" in r.headers["Location"]
