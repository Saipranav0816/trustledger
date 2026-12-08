from app.core.ledger import service as ledger
from app.db import get_db
from tests.conftest import donate, loc, sign


def test_donation_happy_path(as_role, approved_case):
    c = as_role("donor")
    page = c.get(f"/case/{approved_case['code']}").text
    assert "Pay with Razorpay" in page
    don = donate(c, approved_case["code"], 500)
    assert don["status"] == "paid"
    case = get_db().cases.find_one({"_id": approved_case["_id"]})
    assert case["raised"] == 500 and case["state"] == "FUNDING"
    r = c.get(f"/receipt/{don['contribution_id']}")
    assert r.status_code == 200 and don["contribution_id"] in r.text
    assert don["contribution_id"] in c.get("/my-donations").text
    assert ledger.verify()["ok"]
    assert get_db().ledger.find_one({"event": "donation.paid"})["facts"]["amount"] == 500


def test_over_cap_refused(as_role, approved_case):
    c = as_role("donor")
    donate(c, approved_case["code"], 1000)
    r = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "600"})
    assert r.status_code == 400 and "Only ₹500" in r.json()["error"]
    donate(c, approved_case["code"], 500)
    assert get_db().cases.find_one({"_id": approved_case["_id"]})["raised"] == 1500


def test_tampered_signature_refused(as_role, approved_case):
    c = as_role("donor")
    o = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "500"}).json()
    r = c.post("/donate/verify", data={"razorpay_order_id": o["order_id"], "razorpay_payment_id": "pay_X",
                                       "razorpay_signature": sign(o["order_id"], "pay_X", "wrong-secret")},
               follow_redirects=False)
    assert "signature check failed" in loc(r)
    assert get_db().donations.find_one({"razorpay_order_id": o["order_id"]})["status"] == "failed"
    assert get_db().cases.find_one({"_id": approved_case["_id"]})["raised"] == 0


def test_only_donors_and_only_open_cases(as_role, approved_case):
    c = as_role("admin")
    assert c.post(f"/donate/{approved_case['code']}/order", data={"amount": "500"}).status_code == 403
    c = as_role("coordinator")
    from tests.conftest import post_need
    pending = post_need(c)
    c = as_role("donor")
    r = c.post(f"/donate/{pending['code']}/order", data={"amount": "500"})
    assert r.status_code == 400


def test_tampered_donation_amount_detected(as_role, approved_case):
    c = as_role("donor")
    don = donate(c, approved_case["code"], 500)
    get_db().donations.update_one({"_id": don["_id"]}, {"$set": {"amount": 50}})
    res = ledger.verify()
    assert not res["ok"] and "amount" in res["reason"]


def test_razorpay_forced_without_keys_shows_message(as_role, approved_case, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "razorpay_key_secret", "")
    monkeypatch.setattr(get_settings(), "payment_mode", "razorpay")
    c = as_role("donor")
    assert "Razorpay test keys not configured" in c.get(f"/case/{approved_case['code']}").text
    r = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "500"})
    assert r.status_code == 400


def test_fully_funded_hides_donate_form(as_role, funded_case):
    c = as_role("donor")
    html = c.get(f"/case/{funded_case['code']}").text
    assert "Fully funded" in html and "Pay with Razorpay" not in html


def _no_keys(monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "razorpay_key_id", "")
    monkeypatch.setattr(get_settings(), "razorpay_key_secret", "")


def test_demo_gateway_full_payment(as_role, approved_case, monkeypatch):
    import re
    _no_keys(monkeypatch)
    c = as_role("donor")
    page = c.get(f"/case/{approved_case['code']}").text
    assert "DEMO PAYMENT MODE" in page and "checkout.razorpay.com" not in page
    o = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "600"}).json()
    assert o["gateway"] == "demo" and o["order_id"].startswith("order_demo_")
    assert "NO REAL MONEY" in c.get(f"/donate/demo/{o['order_id']}").text
    html = c.post(f"/donate/demo/{o['order_id']}/pay", data={"outcome": "success"}).text
    fields = dict(re.findall(r'name="(razorpay_\w+)" value="([^"]+)"', html))
    r = c.post("/donate/verify", data=fields, follow_redirects=False)
    assert r.headers["location"].startswith("/receipt/")
    don = get_db().donations.find_one({"razorpay_order_id": o["order_id"]})
    assert don["status"] == "paid" and don["gateway"] == "demo"
    assert get_db().cases.find_one({"_id": approved_case["_id"]})["raised"] == 600
    assert "DEMO PAYMENT" in c.get(f"/receipt/{don['contribution_id']}").text
    e = get_db().ledger.find_one({"event": "donation.paid"})
    assert e["extra"]["gateway"].startswith("demo")
    assert ledger.verify()["ok"]
    # cap still enforced in demo mode
    r = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "1000"})
    assert r.status_code == 400


def test_demo_gateway_forged_signature_and_failure(as_role, approved_case, monkeypatch):
    _no_keys(monkeypatch)
    c = as_role("donor")
    o = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "500"}).json()
    # forging with the Razorpay-style secret or any guess is refused
    r = c.post("/donate/verify", data={"razorpay_order_id": o["order_id"], "razorpay_payment_id": "pay_demo_x",
                                       "razorpay_signature": sign(o["order_id"], "pay_demo_x")},
               follow_redirects=False)
    assert "signature check failed" in loc(r)
    o = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "500"}).json()
    r = c.post(f"/donate/demo/{o['order_id']}/pay", data={"outcome": "failure"}, follow_redirects=False)
    assert "failed" in loc(r)
    assert get_db().donations.find_one({"razorpay_order_id": o["order_id"]})["status"] == "failed"
    assert get_db().cases.find_one({"_id": approved_case["_id"]})["raised"] == 0


def test_demo_order_private_to_its_donor(as_role, client, approved_case, monkeypatch):
    _no_keys(monkeypatch)
    c = as_role("donor")
    o = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "500"}).json()
    client.cookies.clear()
    client.post("/register", data={"name": "Other Donor", "email": "o@x.org", "password": "secret1"})
    assert client.get(f"/donate/demo/{o['order_id']}").status_code == 404
    assert client.post(f"/donate/demo/{o['order_id']}/pay", data={"outcome": "success"}).status_code == 404
