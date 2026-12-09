"""Fair-price check: price lookup, form estimate, and yellow flags at 20% above market."""
import pytest

from app.db import get_db
from app.features.fairprice.prices import check


def test_check_math_and_sizes():
    r = check([{"name": "Rice 25 kg bag", "qty": 1, "unit_cost": 1375}, {"name": "Wheelchair", "qty": 1, "unit_cost": 6500}])
    rice = r["rows"][0]
    assert rice["matched"] == "Rice" and rice["fair_unit"] == 45 * 25 and rice["over_pct"] == 22
    assert r["rows"][1]["matched"] is None and r["all_matched"] is False
    assert check([{"name": "Cooking oil 500 ml", "qty": 2, "unit_cost": 80}])["rows"][0]["fair_unit"] == 80


@pytest.mark.features("redflags,fairprice")
def test_flag_when_need_is_20pct_above_market(client, as_role):
    from tests.conftest import post_need
    as_role("coordinator")
    case = post_need(client, title="Ration kit for Gowri", ben_phone="9811100001",
                     item_name=["Rice (kg)", "Toor dal (kg)"], item_qty=["25", "5"], item_cost=["60", "170"])
    f = get_db().flags.find_one({"case_id": str(case["_id"]), "rule": "ABOVE_FAIR_PRICE"})
    assert f and f["severity"] == "yellow"
    ok = post_need(client, title="Ration kit for Hema", ben_phone="9811100002",
                   item_name=["Rice (kg)"], item_qty=["10"], item_cost=["48"])
    assert not get_db().flags.find_one({"case_id": str(ok["_id"]), "rule": "ABOVE_FAIR_PRICE"})


@pytest.mark.features("fairprice")
def test_estimate_endpoint(client, as_role):
    as_role("coordinator")
    d = client.post("/fairprice/estimate", json={"items": [{"name": "Sugar", "qty": 2, "unit_cost": 46}]}).json()
    assert d["fair_matched"] == 92 and d["over_pct"] == 0
    assert "Fair-price check" in client.get("/coordinator").text
