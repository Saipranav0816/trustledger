"""Rupee tracker: four stops, done ones carry the ledger hash of that step."""
import pytest

from app.db import get_db


@pytest.mark.features("tracker")
def test_tracker_stops_follow_the_case(client, funded_case):
    don = get_db().donations.find_one({"case_code": funded_case["code"], "status": "paid"})
    cid = don["contribution_id"]
    s = client.get(f"/api/track/{cid}").json()["stops"]
    assert [x["key"] for x in s] == ["donor", "ngo", "vendor", "village"]
    assert s[0]["done"] and len(s[0]["hash"]) == 64
    assert not s[2]["done"] and not s[3]["done"]
    assert "Rupee tracker" in client.get(f"/trail/{cid}").text
    assert "Watch my rupee travel" in client.get(f"/receipt/{cid}").text
    assert client.get("/track/CN-NOPE").status_code == 404


@pytest.mark.features("tracker")
def test_tracker_village_point_is_rounded(client, funded_case):
    don = get_db().donations.find_one({"case_code": funded_case["code"], "status": "paid"})
    v = client.get(f"/api/track/{don['contribution_id']}").json()["stops"][3]
    assert v["lat"] == round(funded_case["lat"], 2)


@pytest.mark.features("tracker")
def test_tracker_legs_fall_back_to_straight_without_routing(client, funded_case):
    don = get_db().donations.find_one({"case_code": funded_case["code"], "status": "paid"})
    legs = client.get(f"/api/track/{don['contribution_id']}").json()["legs"]
    assert [l["kind"] for l in legs] == ["online", "straight", "straight"]  # ROUTING=off in tests


def test_cached_route_is_used(monkeypatch):
    from app.features.tracker import routes
    get_db().route_cache.insert_one({"key": routes.key((12.9, 77.5), (13.0, 77.6)), "points": [[12.95, 77.55]]})
    assert routes.road((12.9, 77.5), (13.0, 77.6), fetch=False) == [[12.95, 77.55]]
