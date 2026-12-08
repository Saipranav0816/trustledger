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


@pytest.fixture(autouse=True)
def fake_razorpay(monkeypatch):
    """No network in tests: Razorpay order creation returns a fake order id."""
    import itertools

    from app.core.donations import service
    counter = itertools.count(1)
    monkeypatch.setattr(service, "_razorpay_create_order",
                        lambda paise, receipt, notes: {"id": f"order_TEST{next(counter):04d}", "amount": paise})


def sign(order_id, payment_id, secret="test_secret_for_unit_tests"):
    import hashlib
    import hmac
    return hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


def donate(client, case_code, amount):
    """Run a full test-mode payment as the logged-in donor. Returns the donation doc."""
    r = client.post(f"/donate/{case_code}/order", data={"amount": str(amount)})
    assert r.status_code == 200, r.text
    o = r.json()
    pid = "pay_" + o["order_id"][-4:]
    r = client.post("/donate/verify", data={"razorpay_order_id": o["order_id"], "razorpay_payment_id": pid,
                                            "razorpay_signature": sign(o["order_id"], pid)},
                    follow_redirects=False)
    assert r.headers["location"].startswith("/receipt/"), loc(r)
    from app.db import get_db
    return get_db().donations.find_one({"razorpay_order_id": o["order_id"]})
