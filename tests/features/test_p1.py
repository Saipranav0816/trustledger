import pytest

from app.core.ledger import service as ledger
from app.db import get_db
from tests.conftest import deliver_all, donate, jpeg_with_gps, loc, post_need, purchase

P1 = pytest.mark.features("redflags,qr,dashboard,notify")


@P1
def test_features_loaded(client):
    from app.features import loaded
    assert set(loaded) == {"redflags", "qr", "dashboard", "notify"}


@P1
def test_photo_far_from_site_blocks_closure(as_role, bought_case):
    case = deliver_all(as_role, bought_case["code"], lat=13.13, lng=77.59)  # ~18 km north
    flags = list(get_db().flags.find({"case_code": case["code"]}))
    assert [f["rule"] for f in flags] == ["PHOTO_FAR_FROM_SITE"]
    assert "km" in flags[0]["detail"]
    c = as_role("admin")
    assert "open flag" in c.get("/admin").text
    r = c.post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "open red flag" in loc(r)
    assert c.get("/admin/flags").status_code == 200
    assert ledger.verify()["ok"]


@P1
def test_clean_case_has_no_flags_and_closes(as_role, bought_case):
    case = deliver_all(as_role, bought_case["code"])
    assert get_db().flags.count_documents({}) == 0
    r = as_role("admin").post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "closed" in loc(r)


@P1
def test_invoice_over_estimate_and_reused(as_role, funded_case):
    c = as_role("admin")
    purchase(c, funded_case["code"], 1500, "INV-9")  # estimate 1500 -> fine
    assert get_db().flags.count_documents({}) == 0
    # second case reusing the same invoice number
    c = as_role("coordinator")
    case2 = post_need(c, ben_phone="9000000001", ben_name="Lakshmi Devi")
    c = as_role("admin")
    c.post(f"/admin/cases/{case2['_id']}/approve", data={"cap": "1650"})
    donate(as_role("donor"), case2["code"], 1650)
    purchase(as_role("admin"), case2["code"], 1650, "INV-9")
    rules = {f["rule"] for f in get_db().flags.find({"case_code": case2["code"]})}
    assert rules == {"INVOICE_REUSED", "INVOICE_OVER_ESTIMATE"}


@P1
def test_duplicate_beneficiary_and_self_approval(as_role):
    c = as_role("coordinator")
    post_need(c)
    post_need(c)  # same phone
    assert get_db().flags.find_one({"rule": "DUPLICATE_BENEFICIARY"})
    c = as_role("admin")
    own = post_need(c, ben_phone="9111111111", ben_name="Someone Else", ben_village="Other")
    c.post(f"/admin/cases/{own['_id']}/approve", data={"cap": "1500"})
    assert get_db().flags.find_one({"rule": "SELF_APPROVAL", "case_code": own["code"]})


@P1
def test_photo_reused_across_cases(as_role, bought_case):
    deliver_all(as_role, bought_case["code"], seed=3)
    c = as_role("coordinator")
    case2 = post_need(c, ben_phone="9000000002", ben_name="Other Person", ben_village="Elsewhere")
    as_role("admin").post(f"/admin/cases/{case2['_id']}/approve", data={"cap": "1500"})
    donate(as_role("donor"), case2["code"], 1500)
    purchase(as_role("admin"), case2["code"], 1000, "INV-77")
    deliver_all(as_role, case2["code"], seed=3)  # same picture
    f = get_db().flags.find_one({"rule": "PHOTO_REUSED", "case_code": case2["code"]})
    assert f and bought_case["code"] in f["detail"]


@P1
def test_photo_too_old(as_role, bought_case):
    c = as_role("coordinator")
    c.post(f"/deliver/{bought_case['code']}/photo",
           files={"photo": ("p.jpg", jpeg_with_gps(12.9716, 77.5946, taken="2020:01:01 10:00:00"), "image/jpeg")})
    assert get_db().flags.find_one({"rule": "PHOTO_TOO_OLD"})


@P1
def test_qr_on_receipt(as_role, approved_case):
    c = as_role("donor")
    don = donate(c, approved_case["code"], 500)
    html = c.get(f"/receipt/{don['contribution_id']}").text
    assert "data:image/png;base64," in html and f"/trail/{don['contribution_id']}" in html
    assert c.get(f"/qr/{don['contribution_id']}.png").headers["content-type"] == "image/png"


@P1
def test_dashboard_public(client, bought_case):
    client.cookies.clear()
    html = client.get("/dashboard").text
    assert "Total raised" in html and "₹1,500" in html
    assert client.get("/api/stats").json()["spent"] == 1400
    assert "Spending verified" in client.get("/").text


@P1
def test_impact_alerts(as_role, bought_case):
    case = deliver_all(as_role, bought_case["code"])
    r = as_role("admin").post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "verified and closed" in r.headers["location"].replace("+", " "), r.headers["location"]
    steps = [n["step"] for n in get_db().notifications.find().sort("at", 1)]
    assert steps == ["Donated", "Bought", "Delivered", "Closed", "Leftover"]  # bought ₹1,400 of ₹1,500: ₹100 moves to the General Fund
    c = as_role("donor")
    assert "🔔" in c.get("/needs").text
    html = c.get("/notifications").text
    assert "verified and closed" in html
    assert get_db().notifications.count_documents({"read": False}) == 0


@pytest.mark.features("redflags,doesnotexist")
def test_unknown_feature_skipped(client):
    from app.features import loaded
    assert loaded == ["redflags"]
    assert client.get("/").status_code == 200


def test_anchor_merkle_and_check(tmp_path, as_role, bought_case):
    import json

    from scripts import anchor
    db = get_db()
    a = anchor.make_anchor(db)
    assert a["entries"] == db.ledger.count_documents({}) and len(a["merkle_root"]) == 64
    (tmp_path / "x.json").write_text(json.dumps(a))
    assert all(r["ok"] for r in anchor.check_all(db, tmp_path))
    db.ledger.update_one({"seq": 1}, {"$set": {"hash": "f" * 64}})
    assert not any(r["ok"] for r in anchor.check_all(db, tmp_path))


@P1
def test_photo_too_old_uses_ist(as_role, bought_case):
    from datetime import datetime, timedelta, timezone
    created = datetime.fromisoformat(get_db().cases.find_one({"_id": bought_case["_id"]})["created_at"])
    ist_two_hours_before = (created - timedelta(hours=2)).astimezone(timezone(timedelta(hours=5, minutes=30)))
    c = as_role("coordinator")
    c.post(f"/deliver/{bought_case['code']}/photo",
           files={"photo": ("p.jpg", jpeg_with_gps(12.9716, 77.5946, taken=ist_two_hours_before.strftime("%Y:%m:%d %H:%M:%S")), "image/jpeg")})
    assert get_db().flags.find_one({"rule": "PHOTO_TOO_OLD"})
