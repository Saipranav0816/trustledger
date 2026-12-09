import re

from app.config import get_settings
from app.core.ledger import service as ledger
from app.db import get_db
from tests.conftest import deliver_all, donate, jpeg_with_gps, loc, make_png, post_need, purchase


def _photo(c, code):
    r = c.post(f"/deliver/{code}/photo", files={"photo": ("p.jpg", jpeg_with_gps(12.9716, 77.5946), "image/jpeg")},
               follow_redirects=False)
    assert "saved" in loc(r)


def _add_witness(village="Hosahalli", phone="9123456780", name="Sharada Patil"):
    c_resp = None
    return {"name": name, "phone": phone, "role": "ASHA worker", "village": village}


def test_witness_confirmation(as_role, bought_case):
    a = as_role("admin")
    r = a.post("/admin/witnesses", data=_add_witness(), follow_redirects=False)
    assert "Witness added" in loc(r)
    a.post("/admin/witnesses", data=_add_witness(village="Elsewhere", phone="9123456781", name="Far Away"))
    w = get_db().witnesses.find_one({"village": "Hosahalli"})
    far = get_db().witnesses.find_one({"village": "Elsewhere"})
    c = as_role("coordinator")
    page = c.get(f"/deliver/{bought_case['code']}").text
    assert "Sharada Patil" in page and "Far Away" not in page
    _photo(c, bought_case["code"])
    r = c.post(f"/deliver/{bought_case['code']}/send-otp", data={"method": "witness", "witness_id": str(far["_id"])},
               follow_redirects=False)
    assert "same" in loc(r) or "village" in loc(r)
    r = c.post(f"/deliver/{bought_case['code']}/send-otp", data={"method": "witness", "witness_id": str(w["_id"])},
               follow_redirects=False)
    assert "village witness" in loc(r)
    sms = get_db().sms_inbox.find_one(sort=[("at", -1)])
    assert sms["to"] == "9123456780"
    otp = re.search(r"code (\d{6})", sms["text"]).group(1)
    c.post(f"/deliver/{bought_case['code']}/verify-otp", data={"otp": otp})
    case = get_db().cases.find_one({"_id": bought_case["_id"]})
    assert case["state"] == "PROOF_SUBMITTED"
    e = get_db().ledger.find_one({"event": "proof.otp_verified"})
    assert e["facts"]["method"] == "witness" and "ASHA" in e["extra"]["witness"]
    # witness = amber -> not in "close all clean", but can be closed by hand
    a = as_role("admin")
    r = a.post("/admin/close-all-clean", follow_redirects=False)
    assert "No all-green" in loc(r)
    r = a.post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "closed" in loc(r)
    assert ledger.verify()["ok"]


def test_witness_cannot_be_beneficiary(as_role, bought_case):
    a = as_role("admin")
    a.post("/admin/witnesses", data=_add_witness(phone="9876543221", name="Ramesh Kumar"))
    w = get_db().witnesses.find_one()
    c = as_role("coordinator")
    r = c.post(f"/deliver/{bought_case['code']}/send-otp", data={"method": "witness", "witness_id": str(w["_id"])},
               follow_redirects=False)
    assert "cannot be the beneficiary" in loc(r)


def test_paper_slip_raises_yellow_flag_and_blocks_until_resolved(as_role, bought_case):
    c = as_role("coordinator")
    _photo(c, bought_case["code"])
    r = c.post(f"/deliver/{bought_case['code']}/paper", files={"slip": ("s.png", make_png("slip"), "image/png")},
               data={"note": "No phone in family"}, follow_redirects=False)
    assert "LOW_PROOF" in loc(r)
    case = get_db().cases.find_one({"_id": bought_case["_id"]})
    assert case["state"] == "PROOF_SUBMITTED"
    f = get_db().flags.find_one({"rule": "LOW_PROOF"})
    assert f["severity"] == "yellow"
    a = as_role("admin")
    assert "Only a paper slip as proof" in a.get(f"/admin/review/{case['code']}").text
    r = a.post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "open red flag" in loc(r)
    a.post(f"/admin/flags/{f['_id']}/resolve", data={"code": case["code"], "note": "Called the sarpanch, items seen at the house"})
    r = a.post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "closed" in loc(r)
    assert get_db().ledger.find_one({"event": "proof.paper_ack_uploaded"})["facts"]["method"] == "paper"
    assert ledger.verify()["ok"]


def test_close_all_clean_and_spot_check(as_role, bought_case, monkeypatch):
    monkeypatch.setattr(get_settings(), "spot_check_rate", 1.0)
    deliver_all(as_role, bought_case["code"])
    a = as_role("admin")
    html = a.get("/admin").text
    assert "Close all clean (1)" in html
    r = a.post("/admin/close-all-clean", follow_redirects=False)
    assert "Closed 1" in loc(r)
    case = get_db().cases.find_one({"_id": bought_case["_id"]})
    assert case["state"] == "CLOSED" and case["spot_check"]["status"] == "due"
    closed = get_db().ledger.find_one({"event": "case.closed"})
    assert closed["extra"]["batch"] is True and closed["extra"]["spot_check"] is True
    assert "Random spot check" in a.get("/admin").text
    r = a.post(f"/admin/spot-check/{case['code']}", data={"outcome": "ok", "note": "short"}, follow_redirects=False)
    assert "at least 10" in loc(r)
    r = a.post(f"/admin/spot-check/{case['code']}", data={"outcome": "ok", "note": "Called beneficiary, all items received"},
               follow_redirects=False)
    assert "recorded" in loc(r)
    assert get_db().cases.find_one({"_id": case["_id"]})["spot_check"]["status"] == "done"
    assert ledger.verify()["ok"]


def test_far_photo_is_red_and_not_closed_in_batch(as_role, bought_case):
    deliver_all(as_role, bought_case["code"], lat=13.13, lng=77.59)
    a = as_role("admin")
    r = a.post("/admin/close-all-clean", follow_redirects=False)
    assert "No all-green" in loc(r)
    assert "km from the need" in a.get(f"/admin/review/{bought_case['code']}").text


def test_bulk_approve_skips_own(as_role):
    c = as_role("coordinator")
    one = post_need(c)
    two = post_need(c, ben_phone="9000000009", ben_name="Second Person")
    a = as_role("admin")
    own = post_need(a, ben_phone="9000000010", ben_name="Third Person")
    r = a.post("/admin/approve-clean", data={"case_id": [str(one["_id"]), str(two["_id"]), str(own["_id"])]},
               follow_redirects=False)
    assert "Approved 2" in loc(r) and own["code"] in loc(r)
    states = {x["code"]: x["state"] for x in get_db().cases.find()}
    assert states[one["code"]] == "APPROVED" and states[own["code"]] == "PENDING"


def test_auto_approve_and_undo(as_role, monkeypatch):
    monkeypatch.setattr(get_settings(), "auto_approve_max", 5000)
    c = as_role("coordinator")
    case = post_need(c)  # estimate 1500
    assert case["state"] == "APPROVED" and case["auto_approved"] and case["approved_by"] == "system"
    big = post_need(c, ben_phone="9000000011", ben_name="Big Need", item_cost=["5000", "250"])
    assert big["state"] == "PENDING"
    dup = post_need(c)  # same phone -> manual
    assert dup["state"] == "PENDING"
    a = as_role("admin")
    assert "Undo auto-approval" in a.get("/admin").text
    r = a.post(f"/admin/cases/{case['_id']}/undo-auto", follow_redirects=False)
    assert "undone" in loc(r)
    assert get_db().cases.find_one({"_id": case["_id"]})["state"] == "PENDING"
    assert ledger.verify()["ok"]
    a.post(f"/admin/cases/{case['_id']}/approve", data={"cap": "1400"})
    assert ledger.verify()["ok"]


def test_inbox_orders_problems_first(as_role, bought_case):
    deliver_all(as_role, bought_case["code"], lat=13.13, lng=77.59)   # red review
    c = as_role("coordinator")
    post_need(c, ben_phone="9000000012", ben_name="Green Pending")     # green approve
    html = as_role("admin").get("/admin").text
    assert html.index("Check proof and close") < html.index("Approve need")
