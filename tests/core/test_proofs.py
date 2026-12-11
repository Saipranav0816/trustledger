from app.core.ledger import service as ledger
from app.db import get_db
from app.flags import raise_flag
from tests.conftest import deliver_all, jpeg_with_gps, loc


def test_exif_gps_read():
    from app.core.proofs.exif import read_exif
    ex = read_exif(jpeg_with_gps(12.9716, 77.5946, taken="2026:12:09 12:34:56"))
    assert abs(ex["lat"] - 12.9716) < 0.001 and abs(ex["lng"] - 77.5946) < 0.001
    assert ex["taken_at"].startswith("2026-12-09")


def test_full_flow_to_closed(as_role, bought_case):
    case = deliver_all(as_role, bought_case["code"])
    assert case["state"] == "PROOF_SUBMITTED"
    c = as_role("admin")
    assert "Check proof and close" in c.get("/admin").text
    assert c.get(f"/admin/review/{case['code']}").status_code == 200
    r = c.post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "verified and closed" in loc(r), loc(r)
    case = get_db().cases.find_one({"_id": case["_id"]})
    assert case["state"] == "CLOSED"
    assert ledger.verify()["ok"]
    # trail page shows every step
    don = get_db().donations.find_one()
    html = c.get(f"/trail/{don['contribution_id']}").text
    for step in ["Need posted", "approved", "Donation received", "Items bought", "Delivery photo uploaded",
                 "Delivery confirmed with a one-time code", "Verified &amp; closed", "Ledger verified"]:
        assert step in html, step
    assert "Ramesh" not in html


def test_cannot_close_without_proof(as_role, bought_case):
    c = as_role("admin")
    r = c.post(f"/admin/review/{bought_case['code']}/close", follow_redirects=False)
    assert "Closure blocked" in loc(r)
    # photo only, no OTP: still blocked
    c = as_role("coordinator")
    c.post(f"/deliver/{bought_case['code']}/photo",
           files={"photo": ("p.jpg", jpeg_with_gps(12.97, 77.59), "image/jpeg")})
    assert get_db().cases.find_one({"code": bought_case["code"]})["state"] == "ALLOCATED"
    c = as_role("admin")
    r = c.post(f"/admin/review/{bought_case['code']}/close", follow_redirects=False)
    assert "Closure blocked" in loc(r)


def test_wrong_otp_and_limits(as_role, bought_case):
    c = as_role("coordinator")
    r = c.post(f"/deliver/{bought_case['code']}/verify-otp", data={"otp": "123456"}, follow_redirects=False)
    assert "No active code" in loc(r)
    c.post(f"/deliver/{bought_case['code']}/send-otp")
    assert get_db().otps.find_one()["hash"] != ""  # stored hashed
    for _ in range(5):
        r = c.post(f"/deliver/{bought_case['code']}/verify-otp", data={"otp": "000000x"}, follow_redirects=False)
    r = c.post(f"/deliver/{bought_case['code']}/verify-otp", data={"otp": "000000"}, follow_redirects=False)
    assert "Too many" in loc(r)


def test_photo_without_any_location_refused(as_role, bought_case):
    import io

    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (8, 8)).save(buf, "PNG")
    c = as_role("coordinator")
    r = c.post(f"/deliver/{bought_case['code']}/photo", files={"photo": ("p.png", buf.getvalue(), "image/png")},
               follow_redirects=False)
    assert "No location" in loc(r)
    r = c.post(f"/deliver/{bought_case['code']}/photo", files={"photo": ("p.png", buf.getvalue(), "image/png")},
               data={"lat": "12.9", "lng": "77.5"}, follow_redirects=False)
    assert "saved" in loc(r)


def test_open_flag_blocks_closure_until_resolved(as_role, bought_case):
    case = deliver_all(as_role, bought_case["code"])
    flag = raise_flag(str(case["_id"]), "PHOTO_FAR_FROM_SITE", "Photo taken 18.2 km from the village")
    c = as_role("admin")
    r = c.post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "open red flag" in loc(r)
    r = c.post(f"/admin/flags/{flag['_id']}/resolve", data={"code": case["code"], "note": "short"},
               follow_redirects=False)
    assert "at least 10" in loc(r)
    c.post(f"/admin/flags/{flag['_id']}/resolve",
           data={"code": case["code"], "note": "Called beneficiary, delivery confirmed at relative's house"})
    r = c.post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "verified and closed" in loc(r)
    assert ledger.verify()["ok"]


def test_send_back_needs_new_proof(as_role, bought_case):
    case = deliver_all(as_role, bought_case["code"])
    c = as_role("admin")
    r = c.post(f"/admin/review/{case['code']}/send-back", data={"reason": "Photo is blurry"}, follow_redirects=False)
    assert "sent back" in loc(r)
    case = get_db().cases.find_one({"_id": case["_id"]})
    assert case["state"] == "ALLOCATED" and case["proof_round"] == 2
    case = deliver_all(as_role, case["code"], seed=5)
    assert case["state"] == "PROOF_SUBMITTED"


def test_admin_cannot_close_own_case(as_role):
    from tests.conftest import donate, post_need, purchase
    c = as_role("admin")
    case = post_need(c)
    c = as_role("admin2")
    c.post(f"/admin/cases/{case['_id']}/approve", data={"cap": "1500"})
    c = as_role("donor")
    donate(c, case["code"], 1500)
    c = as_role("admin2")
    purchase(c, case["code"], 1000)
    deliver_all(as_role, case["code"])
    c = as_role("admin")
    r = c.post(f"/admin/review/{case['code']}/close", follow_redirects=False)
    assert "Separation of duties" in loc(r)


def test_sms_inbox_staff_only(as_role):
    assert as_role("donor").get("/sms-inbox").status_code == 403
    assert as_role("coordinator").get("/sms-inbox").status_code == 200


def test_public_photo_has_no_exif_and_original_is_staff_only(as_role, client, bought_case):
    import io

    from PIL import Image
    deliver_all(as_role, bought_case["code"])
    ph = get_db().proofs.find_one({"kind": "photo"})
    client.cookies.clear()
    assert client.get(f"/uploads/{ph['file']}").status_code == 404
    r = client.get(f"/uploads/{ph['public_file']}")
    assert r.status_code == 200
    assert not Image.open(io.BytesIO(r.content)).getexif().get_ifd(0x8825)
    assert ph["public_file"] in client.get(f"/case/{bought_case['code']}").text
    c = as_role("coordinator")
    assert c.get(f"/uploads/{ph['file']}").status_code == 200


def test_send_back_reason_shown_to_coordinator(as_role, bought_case):
    case = deliver_all(as_role, bought_case["code"])
    as_role("admin").post(f"/admin/review/{case['code']}/send-back", data={"reason": "Photo is blurry"})
    c = as_role("coordinator")
    assert "Photo is blurry" in c.get(f"/deliver/{case['code']}").text
    assert "Photo is blurry" in c.get("/coordinator").text
