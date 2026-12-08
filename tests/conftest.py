import os

os.environ["MONGO_URL"] = "mongomock://localhost"
os.environ["MONGO_DB"] = "trustledger_test"
os.environ.setdefault("FEATURES", "")
os.environ["AUTO_SEED"] = "true"
os.environ["UPLOAD_DIR"] = "/tmp/tl_test_uploads"
os.environ["RAZORPAY_KEY_ID"] = "rzp_test_dummykey"
os.environ["RAZORPAY_KEY_SECRET"] = "test_secret_for_unit_tests"

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    from app import db
    from app.config import get_settings

    get_settings.cache_clear()
    db.reset_db()
    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c


def login(client, email, password="demo1234"):
    r = client.post("/login", data={"email": email, "password": password}, follow_redirects=False)
    assert r.status_code == 303, r.text
    return r


@pytest.fixture()
def as_role(client):
    def _as(role):
        email = {"admin": "admin@demo.org", "admin2": "admin2@demo.org",
                 "coordinator": "coord@demo.org", "donor": "donor@demo.org"}[role]
        client.cookies.clear()
        login(client, email)
        return client
    return _as
