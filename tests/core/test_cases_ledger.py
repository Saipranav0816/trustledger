from app.core.ledger import service as ledger
from app.db import get_db
from tests.conftest import loc, post_need


def test_post_and_approve_need(as_role):
    c = as_role("coordinator")
    case = post_need(c)
    assert case["state"] == "PENDING" and case["estimate"] == 1500 and case["code"] == "TL-0001"
    assert c.get("/coordinator").status_code == 200
    c = as_role("admin")
    assert "TL-0001" in c.get("/admin").text
    r = c.post(f"/admin/cases/{case['_id']}/approve", data={"cap": "1500"}, follow_redirects=False)
    assert "Approved" in loc(r)
    case = get_db().cases.find_one({"_id": case["_id"]})
    assert case["state"] == "APPROVED" and case["cap"] == 1500
    entries = list(get_db().ledger.find().sort("seq", 1))
    assert [e["event"] for e in entries] == ["case.created", "case.approved"]
    assert ledger.verify()["ok"]


def test_admin_cannot_approve_own_need(as_role):
    c = as_role("admin")
    case = post_need(c)
    r = c.post(f"/admin/cases/{case['_id']}/approve", data={"cap": "1500"}, follow_redirects=False)
    assert "Separation" in loc(r)
    assert get_db().cases.find_one({"_id": case["_id"]})["state"] == "PENDING"
    c = as_role("admin2")
    r = c.post(f"/admin/cases/{case['_id']}/approve", data={"cap": "1500"}, follow_redirects=False)
    assert "Approved" in loc(r)


def test_cap_limited_and_reject(as_role):
    c = as_role("coordinator")
    case = post_need(c)
    c = as_role("admin")
    r = c.post(f"/admin/cases/{case['_id']}/approve", data={"cap": "5000"}, follow_redirects=False)
    assert "Cap cannot exceed" in loc(r)
    r = c.post(f"/admin/cases/{case['_id']}/reject", data={"reason": "Duplicate request"}, follow_redirects=False)
    assert "Rejected" in loc(r)
    assert get_db().cases.find_one({"_id": case["_id"]})["state"] == "REJECTED"


def test_invalid_need_rejected(as_role):
    c = as_role("coordinator")
    r = c.post("/needs/new", data={"title": "x", "ben_name": "A", "ben_phone": "12", "ben_village": "V",
                                   "item_name": ["a"], "item_qty": ["1"], "item_cost": ["1"], "lat": "1", "lng": "1"})
    assert r.status_code == 400


def test_donor_cannot_post_need(as_role):
    c = as_role("donor")
    r = c.post("/needs/new", data={"title": "test"}, follow_redirects=False)
    assert r.status_code == 403


def test_public_pages_mask_beneficiary(client, approved_case):
    client.cookies.clear()
    html = client.get(f"/case/{approved_case['code']}").text
    assert "R*** K***" in html and "Ramesh" not in html and "9876543221" not in html
    assert "R*** K***" in client.get("/needs").text
    assert client.get("/ledger").status_code == 200
    assert "Ramesh" not in client.get("/ledger").text


def test_pending_case_hidden_from_public(as_role, client):
    c = as_role("coordinator")
    case = post_need(c)
    client.cookies.clear()
    assert client.get(f"/case/{case['code']}").status_code == 404


def test_tamper_detection(approved_case, client):
    assert ledger.verify()["ok"]
    # edit the approved cap directly in the database
    get_db().cases.update_one({"_id": approved_case["_id"]}, {"$set": {"cap": 99999}})
    res = ledger.verify()
    assert not res["ok"] and res["broken_at"] == 2 and "cap" in res["reason"]
    assert "Something was changed" in client.get("/ledger?verify=1").text
    get_db().cases.update_one({"_id": approved_case["_id"]}, {"$set": {"cap": 1500}})
    assert ledger.verify()["ok"]
    # edit a ledger entry itself
    get_db().ledger.update_one({"seq": 1}, {"$set": {"facts.estimate": 1}})
    res = ledger.verify()
    assert not res["ok"] and res["broken_at"] == 1


def test_public_location_rounded(client, approved_case):
    client.cookies.clear()
    row = client.get("/api/cases").json()[0]
    assert row["lat"] == 12.97 and row["lng"] == 77.59
    assert "12.97," in client.get(f"/case/{approved_case['code']}").text
