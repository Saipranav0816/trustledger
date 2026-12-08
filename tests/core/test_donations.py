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


def test_missing_keys_message(as_role, approved_case, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "razorpay_key_secret", "")
    c = as_role("donor")
    assert "Razorpay test keys not configured" in c.get(f"/case/{approved_case['code']}").text
    r = c.post(f"/donate/{approved_case['code']}/order", data={"amount": "500"})
    assert r.status_code == 400


def test_fully_funded_hides_donate_form(as_role, funded_case):
    c = as_role("donor")
    html = c.get(f"/case/{funded_case['code']}").text
    assert "Fully funded" in html and "Pay with Razorpay" not in html
