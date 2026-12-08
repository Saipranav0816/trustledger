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


def loc(r):
    """Decoded redirect location (messages are URL-encoded)."""
    from urllib.parse import unquote_plus
    return unquote_plus(r.headers["location"])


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


NEED_FORM = {
    "title": "School kit for 2 children", "description": "Bags, books, uniforms",
    "ben_name": "Ramesh Kumar", "ben_phone": "9876543221", "ben_village": "Hosahalli",
    "item_name": ["School bag", "Notebook set"], "item_qty": ["2", "2"], "item_cost": ["500", "250"],
    "lat": "12.9716", "lng": "77.5946",
}


def post_need(client, **over):
    data = {**NEED_FORM, **over}
    r = client.post("/needs/new", data=data, follow_redirects=False)
    assert r.status_code == 303, r.text
    from app.db import get_db
    return get_db().cases.find_one(sort=[("_id", -1)])


@pytest.fixture()
def approved_case(as_role):
    """A case posted by the coordinator and approved by admin (cap = estimate 1500)."""
    c = as_role("coordinator")
    case = post_need(c)
    c = as_role("admin")
    r = c.post(f"/admin/cases/{case['_id']}/approve", data={"cap": "1500"}, follow_redirects=False)
    assert "Approved" in loc(r), loc(r)
    from app.db import get_db
    return get_db().cases.find_one({"_id": case["_id"]})
