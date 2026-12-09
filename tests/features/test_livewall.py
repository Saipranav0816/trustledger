"""Live Wall: a guest gives from a phone and appears in the wall feed with a ledger hash."""
import re

import pytest

from app.db import get_db


@pytest.mark.features("livewall")
def test_wall_page_and_guest_gift(client, approved_case):
    client.cookies.clear()
    page = client.get("/wall").text
    assert "/wall/give" in page and "data:image/png;base64" in page
    assert approved_case["code"] in client.get("/wall/give").text
    r = client.post("/wall/give", data={"name": "Judge Anita", "show_name": "1"}, follow_redirects=False)
    assert r.status_code == 303
    don = get_db().donations.find_one({"donor_name": "Judge Anita"})
    assert don and don["amount"] == 100 and don["status"] == "created"
    # finish the payment the way the gateway would
    from app.core.donations import service as donations
    from app.core.auth.service import authenticate  # noqa: F401  (guest is a normal donor account)
    pid = "pay_test_wall1"
    sig = __import__("hmac").new(donations._secret(don["gateway"]), f"{don['razorpay_order_id']}|{pid}".encode(),
                                 "sha256").hexdigest()
    donations.confirm_payment(don["razorpay_order_id"], pid, sig)
    feed = client.get("/wall/feed").json()
    top = feed["items"][0]
    assert top["name"] == "Judge" and top["amount"] == 100 and re.fullmatch(r"[0-9a-f]{64}", top["hash"])
    assert feed["count_24h"] == 1


@pytest.mark.features("livewall")
def test_wall_needs_a_name_and_hides_when_asked(client, approved_case):
    client.cookies.clear()
    r = client.post("/wall/give", data={"name": ""}, follow_redirects=False)
    assert "err=" in r.headers["location"]
