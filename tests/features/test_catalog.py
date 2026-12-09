"""Addable village items: propose -> appears in Today -> another admin approves -> on the form."""
import pytest

from app.db import get_db


@pytest.mark.features("catalog")
def test_propose_approve_and_use(client, as_role):
    as_role("coordinator")
    assert "Rice (kg)" in client.get("/catalog").text  # starter list
    r = client.post("/catalog/propose", data={"name": "Mosquito net", "unit": "piece", "ref_price": "250",
                                              "aliases": "net"}, follow_redirects=False)
    assert r.status_code == 303
    dup = client.post("/catalog/propose", data={"name": "mosquito  NET", "unit": "piece", "ref_price": "250"},
                      follow_redirects=False)
    assert "already" in dup.headers["location"].replace("+", " ") or "already" in client.get(dup.headers["location"]).text
    item = get_db().catalog_items.find_one({"name": "Mosquito net"})
    assert item["status"] == "pending"
    as_role("admin")
    assert "New village item to approve" in client.get("/admin").text
    client.post(f"/catalog/{item['_id']}/decide", data={"action": "approve"})
    assert get_db().catalog_items.find_one({"_id": item["_id"]})["status"] == "approved"
    assert get_db().ledger.find_one({"event": "catalog.approved"})
    as_role("coordinator")
    assert "Mosquito net" in client.get("/coordinator").text


@pytest.mark.features("catalog")
def test_admin_cannot_approve_own_item(client, as_role):
    as_role("admin")
    client.post("/catalog/propose", data={"name": "Torch", "unit": "piece", "ref_price": "200"})
    item = get_db().catalog_items.find_one({"name": "Torch"})
    client.post(f"/catalog/{item['_id']}/decide", data={"action": "approve"})
    assert get_db().catalog_items.find_one({"_id": item["_id"]})["status"] == "pending"
    as_role("admin2")
    client.post(f"/catalog/{item['_id']}/decide", data={"action": "approve"})
    assert get_db().catalog_items.find_one({"_id": item["_id"]})["status"] == "approved"
