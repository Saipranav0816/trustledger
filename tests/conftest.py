import os

os.environ["MONGO_URL"] = "mongomock://localhost"
os.environ["MONGO_DB"] = "trustledger_test"
os.environ.setdefault("FEATURES", "")
os.environ["AUTO_SEED"] = "true"
os.environ["UPLOAD_DIR"] = "/tmp/tl_test_uploads"
os.environ["RAZORPAY_KEY_ID"] = "rzp_test_dummykey"
os.environ["RAZORPAY_KEY_SECRET"] = "test_secret_for_unit_tests"
os.environ["SPOT_CHECK_RATE"] = "0"
os.environ["AUTO_APPROVE_MAX"] = "0"
os.environ["DEMO_DATA"] = "false"
os.environ["ROUTING"] = "off"  # no internet calls in tests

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


def make_png(seed: str = "") -> bytes:
    import io

    from PIL import Image
    img = Image.new("RGB", (16, 16), (hash(seed) % 255, 10, 10))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def purchase(client, case_code, amount, invoice_no="INV-1", dispatch=True, file_bytes=None):
    data = {"vendor": "Sri Ganesh Stores", "invoice_no": invoice_no, "amount": str(amount),
            "item_name": ["School bag", "Notebook set"], "item_qty": ["2", "2"]}
    if dispatch:
        data["dispatch"] = "1"
    return client.post(f"/admin/purchase/{case_code}", data=data,
                       files={"invoice": ("invoice.png", file_bytes or make_png(invoice_no), "image/png")},
                       follow_redirects=False)


@pytest.fixture()
def funded_case(as_role, approved_case):
    """Approved case fully funded with ₹1500 by the demo donor."""
    c = as_role("donor")
    donate(c, approved_case["code"], 1500)
    from app.db import get_db
    return get_db().cases.find_one({"_id": approved_case["_id"]})


def jpeg_with_gps(lat, lng, taken=None, seed=0):
    """A small JPEG carrying EXIF GPS + capture time (like a phone photo). Default time = now in IST
    (a fixed date made the PHOTO_TOO_OLD rule fire once the clock passed it)."""
    import io
    if taken is None:
        from datetime import datetime, timedelta, timezone
        taken = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y:%m:%d %H:%M:%S")

    from PIL import Image
    img = Image.new("RGB", (64, 64), (seed % 255, 120, 200))
    for x in range(0, 64, 8):  # some structure so perceptual hashes differ by seed
        for y in range(0, 64, 8):
            img.putpixel((x, y), ((x * seed) % 255, (y * 7) % 255, (x + y + seed) % 255))
    exif = Image.Exif()

    def dms(v):
        v = abs(v); d = int(v); m = int((v - d) * 60); s = round(((v - d) * 60 - m) * 60, 2)
        return (d, m, s)
    exif[0x8825] = {1: "N" if lat >= 0 else "S", 2: dms(lat), 3: "E" if lng >= 0 else "W", 4: dms(lng)}
    exif[306] = taken
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def deliver_all(client_factory, case_code, lat=12.9716, lng=77.5946, seed=0):
    """As coordinator: upload photo + send and confirm OTP. Returns the case."""
    import re

    from app.db import get_db
    c = client_factory("coordinator")
    r = c.post(f"/deliver/{case_code}/photo", files={"photo": ("p.jpg", jpeg_with_gps(lat, lng, seed=seed), "image/jpeg")},
               follow_redirects=False)
    assert "Delivery photo saved" in loc(r), loc(r)
    c.post(f"/deliver/{case_code}/send-otp")
    sms = get_db().sms_inbox.find_one({"case_code": case_code}, sort=[("at", -1)])
    code = re.search(r"code (\d{6})", sms["text"]).group(1)
    r = c.post(f"/deliver/{case_code}/verify-otp", data={"otp": code}, follow_redirects=False)
    assert "confirmed" in loc(r), loc(r)
    return get_db().cases.find_one({"code": case_code})


@pytest.fixture()
def bought_case(as_role, funded_case):
    c = as_role("admin")
    purchase(c, funded_case["code"], 1400)
    from app.db import get_db
    return get_db().cases.find_one({"_id": funded_case["_id"]})
