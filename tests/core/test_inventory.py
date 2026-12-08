from app.core.ledger import service as ledger
from app.db import get_db
from tests.conftest import loc, purchase


def test_purchase_moves_case_to_allocated(as_role, funded_case):
    c = as_role("admin")
    assert "Record purchase" in c.get("/admin").text
    r = purchase(c, funded_case["code"], 1400)
    assert "Purchase recorded" in loc(r), loc(r)
    case = get_db().cases.find_one({"_id": funded_case["_id"]})
    assert case["spent"] == 1400 and case["state"] == "ALLOCATED"
    batches = list(get_db().batches.find())
    assert len(batches) == 2 and all(b["balance"] == 0 and b["qty_out"] == 2 for b in batches)
    events = [e["event"] for e in get_db().ledger.find().sort("seq", 1)]
    assert events.count("stock.moved") == 4 and "purchase.recorded" in events
    p = get_db().purchases.find_one()
    assert c.get(f"/uploads/{p['invoice_file']}").status_code == 200
    assert ledger.verify()["ok"]


def test_overspend_refused(as_role, funded_case):
    c = as_role("admin")
    r = purchase(c, funded_case["code"], 2000)
    assert "Overspend blocked" in loc(r)
    purchase(c, funded_case["code"], 1000, "INV-1")
    r = purchase(c, funded_case["code"], 600, "INV-2")
    assert "Overspend blocked" in loc(r)


def test_negative_stock_refused(as_role, funded_case):
    c = as_role("admin")
    purchase(c, funded_case["code"], 1000, dispatch=False)
    b = get_db().batches.find_one()
    assert b["balance"] == 2
    r = c.post(f"/admin/stock/{b['batch_id']}/out", data={"qty": "3"}, follow_redirects=False)
    assert "Negative stock blocked" in loc(r)
    r = c.post(f"/admin/stock/{b['batch_id']}/out", data={"qty": "2"}, follow_redirects=False)
    assert "dispatched" in loc(r)
    assert get_db().batches.find_one({"_id": b["_id"]})["balance"] == 0
    assert c.get("/admin/stock").status_code == 200


def test_cannot_buy_before_funding(as_role, approved_case):
    c = as_role("admin")
    r = purchase(c, approved_case["code"], 100)
    assert "only after donations" in loc(r)


def test_bad_file_type_refused(as_role, funded_case):
    c = as_role("admin")
    r = c.post(f"/admin/purchase/{funded_case['code']}",
               data={"vendor": "V", "invoice_no": "I", "amount": "10", "item_name": ["x"], "item_qty": ["1"]},
               files={"invoice": ("x.exe", b"MZ", "application/octet-stream")}, follow_redirects=False)
    assert "Upload a JPG" in loc(r)


def test_path_traversal_blocked(client):
    assert client.get("/uploads/..%2F..%2Fetc%2Fpasswd").status_code == 404


def test_stock_tamper_detected(as_role, funded_case):
    c = as_role("admin")
    purchase(c, funded_case["code"], 1000, dispatch=False)
    get_db().batches.update_one({}, {"$set": {"balance": 50}})
    assert not ledger.verify()["ok"]
