import pytest

import app as app_module
from database import db


@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db()
    db.seed_db()
    return db.get_user_by_email("demo@spendly.com")["id"]


@pytest.fixture()
def client(tmp_db):
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


@pytest.fixture()
def empty_user(tmp_db):
    return db.create_user("New Person", "new@example.com", "secret123")


def login(client, email="demo@spendly.com", password="demo123"):
    return client.post("/login", data={"email": email, "password": password})
