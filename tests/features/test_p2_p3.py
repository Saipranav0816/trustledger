import re

import pyotp
import pytest

from app.core.ledger import service as ledger
from app.db import get_db
from tests.conftest import deliver_all, donate, loc

P2P3 = pytest.mark.features("notify,myimpact,concerns,trust,signatures,thanks")


def _close(as_role, case):
    case = deliver_all(as_role, case["code"])
    as_role("admin").post(f"/admin/review/{case['code']}/close")
    return case


@P2P3
def test_my_impact_and_card(as_role, bought_case):
    _close(as_role, bought_case)
    c = as_role("donor")
    html = c.get("/my-impact").text
    assert "Families helped" in html and "Hosahalli" in html and "₹1,500" in html
    r = c.get("/my-impact/card.png")
    assert r.status_code == 200 and r.content[:4] == b"\x89PNG"
    assert as_role("admin").get("/my-impact").status_code == 403


@P2P3
def test_concern_raise_and_answer(as_role, client, approved_case):
    client.cookies.clear()
    r = client.post(f"/case/{approved_case['code']}/concern", data={"text": "Is this family already helped by another NGO?",
                                                                    "name": "Villager"}, follow_redirects=False)
    assert "Thank you" in loc(r)
    assert "Waiting for an admin answer" in client.get(f"/case/{approved_case['code']}").text
    a = as_role("admin")
    assert "public question" in a.get("/admin").text
    cid = get_db().concerns.find_one()["_id"]
    a.post(f"/admin/concerns/{cid}/answer", data={"answer": "Checked with the panchayat: no other NGO support."})
    assert "Checked with the panchayat" in a.get(f"/case/{approved_case['code']}").text
    events = [e["event"] for e in get_db().ledger.find()]
    assert "concern.raised" in events and "concern.answered" in events
    assert ledger.verify()["ok"]


@P2P3
def test_trust_score(as_role, client, bought_case):
    s0 = client.get("/api/trust").json()
    assert 0 <= s0["score"] <= 100 and len(s0["parts"]) == 3  # no closed need yet: speed part left out
    _close(as_role, bought_case)
    assert len(client.get("/api/trust").json()["parts"]) == 4
    s1 = client.get("/api/trust").json()
    assert s1["score"] >= s0["score"]  # nothing overdue before close, so closing can only keep or raise it
    assert "Trust Score" in client.get("/").text


@pytest.mark.features("trust")
def test_trust_without_concerns_and_no_data(client, bought_case):
    assert len(client.get("/api/trust").json()["parts"]) == 2


@pytest.mark.features("trust")
def test_trust_no_data_yet(client):
    t = client.get("/api/trust").json()
    assert t["score"] is None and "not enough data" in client.get("/").text


@P2P3
def test_signatures(as_role, bought_case):
    _close(as_role, bought_case)
    from app.features.signatures import verify_all
    v = verify_all()
    assert v["ok"] >= 4 and not v["bad"]
    assert get_db().ledger.find_one({"event": "case.closed"})["sig"]["by"] == "admin@demo.org"
    assert ledger.verify()["ok"]  # sig is outside the hash
    html = as_role("admin").get("/ledger?verify=1").text
    assert "valid personal signature" in html
    e = get_db().ledger.find_one({"event": "case.closed"})
    get_db().ledger.update_one({"_id": e["_id"]}, {"$set": {"sig.signature": "00" * 64}})
    assert verify_all()["bad"] == [e["seq"]]
    get_db().ledger.update_one({"_id": e["_id"]}, {"$unset": {"sig": ""}})
    assert verify_all()["missing"] == [e["seq"]]


@P2P3
def test_thanks(as_role, bought_case):
    case = deliver_all(as_role, bought_case["code"])
    c = as_role("coordinator")
    assert "thank-you from the family" in c.get(f"/deliver/{case['code']}").text
    r = c.post(f"/deliver/{case['code']}/thanks", data={"message": "Thank you so much"}, follow_redirects=False)
    assert "must agree" in loc(r)
    c.post(f"/deliver/{case['code']}/thanks", data={"message": "Thank you so much", "consent": "1"})
    d = as_role("donor")
    don = get_db().donations.find_one()
    assert "Thank you so much" in d.get(f"/trail/{don['contribution_id']}").text
    assert get_db().notifications.find_one({"step": "Thank-you"})


@pytest.mark.features("twofa")
def test_admin_2fa(client):
    r = client.post("/login", data={"email": "admin@demo.org", "password": "demo1234"}, follow_redirects=False)
    assert r.headers["location"] == "/2fa/setup"
    assert client.get("/admin", follow_redirects=False).status_code == 303  # not logged in yet
    html = client.get("/2fa/setup").text
    secret = re.search(r'<p class="hash text-xs text-center">([A-Z2-7]+)</p>', html).group(1)
    r = client.post("/2fa", data={"code": "000000"}, follow_redirects=False)
    assert "Wrong" in loc(r)
    r = client.post("/2fa", data={"code": pyotp.TOTP(secret).now()}, follow_redirects=False)
    assert r.headers["location"] == "/admin"
    assert client.get("/admin").status_code == 200
    client.cookies.clear()
    r = client.post("/login", data={"email": "admin@demo.org", "password": "demo1234"}, follow_redirects=False)
    assert r.headers["location"] == "/2fa"
    client.cookies.clear()
    r = client.post("/login", data={"email": "donor@demo.org", "password": "demo1234"}, follow_redirects=False)
    assert r.headers["location"] == "/needs"


@pytest.mark.features("redflags,notify")
def test_core_unaffected_without_twofa(client):
    r = client.post("/login", data={"email": "admin@demo.org", "password": "demo1234"}, follow_redirects=False)
    assert r.headers["location"] == "/admin"
