"""General Fund: give without picking a need; an admin shares it to approved needs.
Written 9 Dec, NOT run yet (team rule: test after the whole build is complete)."""
from app.db import get_db
from tests.conftest import loc, sign


def give_general(client, amount):
    r = client.post("/give/order", data={"amount": str(amount)})
    assert r.status_code == 200, r.text
    o = r.json()
    pid = "pay_" + o["order_id"][-4:]
    r = client.post("/donate/verify", data={"razorpay_order_id": o["order_id"], "razorpay_payment_id": pid,
                                            "razorpay_signature": sign(o["order_id"], pid)}, follow_redirects=False)
    assert r.headers["location"].startswith("/receipt/"), loc(r)
    return get_db().donations.find_one({"razorpay_order_id": o["order_id"]})


def test_general_gift_goes_to_pool_not_a_need(as_role):
    c = as_role("donor")
    g = give_general(c, 1000)
    assert g["kind"] == "general" and g["status"] == "paid" and g["case_id"] is None and g["allocated"] == 0
    assert get_db().ledger.find_one({"event": "fund.donation_paid", "facts.contribution_id": g["contribution_id"]})
    assert "General Fund" in c.get(f"/receipt/{g['contribution_id']}").text
    assert "General Fund" in c.get("/my-donations").text


def test_admin_shares_oldest_first_and_donor_can_follow(as_role, approved_case):
    c = as_role("donor")
    g1 = give_general(c, 400)
    g2 = give_general(c, 1000)
    c = as_role("admin")
    r = c.post("/admin/fund/allocate", data={"case_code": approved_case["code"], "amount": "600"}, follow_redirects=False)
    assert "locked to" in loc(r), loc(r)
    db = get_db()
    assert db.donations.find_one({"_id": g1["_id"]})["allocated"] == 400
    assert db.donations.find_one({"_id": g2["_id"]})["allocated"] == 200
    case = db.cases.find_one({"_id": approved_case["_id"]})
    assert case["raised"] == 600 and case["state"] == "FUNDING"
    shares = list(db.donations.find({"kind": "share"}))
    assert sorted(s["amount"] for s in shares) == [200, 400]
    from app.core.ledger import service as ledger
    assert ledger.verify()["ok"]
    r = c.get(f"/trail/{shares[0]['contribution_id']}")
    assert r.status_code == 200 and "General Fund" in r.text


def test_cannot_share_above_cap_or_pool(as_role, approved_case):
    c = as_role("donor")
    give_general(c, 3000)
    c = as_role("admin")
    r = c.post("/admin/fund/allocate", data={"case_code": approved_case["code"], "amount": "2000"}, follow_redirects=False)
    assert "only needs" in loc(r)
    # the full remaining cap is fine
    c.post("/admin/fund/allocate", data={"case_code": approved_case["code"], "amount": "1500"}, follow_redirects=False)
    assert get_db().cases.find_one({"_id": approved_case["_id"]})["raised"] == 1500


def test_admin_cannot_share_to_own_need(as_role):
    from tests.conftest import post_need
    c = as_role("admin")
    case = post_need(c, ben_phone="9000011111")
    c = as_role("admin2")
    c.post(f"/admin/cases/{case['_id']}/approve", data={"cap": "1500"}, follow_redirects=False)
    c = as_role("donor")
    give_general(c, 500)
    c = as_role("admin")
    r = c.post("/admin/fund/allocate", data={"case_code": case["code"], "amount": "500"}, follow_redirects=False)
    assert "another admin" in loc(r)


def test_tampering_with_allocated_is_caught(as_role, approved_case):
    c = as_role("donor")
    g = give_general(c, 1000)
    c = as_role("admin")
    c.post("/admin/fund/allocate", data={"case_code": approved_case["code"], "amount": "500"}, follow_redirects=False)
    get_db().donations.update_one({"_id": g["_id"]}, {"$set": {"allocated": 0}})
    from app.core.ledger import service as ledger
    assert not ledger.verify()["ok"]


def test_pool_shows_in_today_inbox(as_role):
    c = as_role("donor")
    give_general(c, 700)
    c = as_role("admin")
    assert "Share the General Fund" in c.get("/admin").text


def test_leftover_moves_to_fund_at_close(as_role, funded_case):
    """Bought under budget -> at close the unspent money becomes a General Fund gift; Verify stays green."""
    from tests.conftest import purchase, deliver_all
    c = as_role("admin")
    purchase(c, funded_case["code"], 1200)
    deliver_all(lambda role: as_role(role), funded_case["code"])
    c = as_role("admin2")  # admin bought it; a different admin closes
    c.post(f"/admin/review/{funded_case['code']}/close", follow_redirects=False)
    db = get_db()
    case = db.cases.find_one({"_id": funded_case["_id"]})
    assert case["raised"] == 1200 and case["spent"] == 1200
    gift = db.donations.find_one({"source": "leftover", "from_case": funded_case["code"]})
    assert gift and gift["amount"] == 300 and gift["kind"] == "general"
    from app.core.ledger import service as ledger
    assert ledger.verify()["ok"]
