from app.core.auth.hardening import same_origin
from app.core.ledger import service as ledger
from app.db import get_db

def test_origin_guard():
    base = "https://example.org"
    assert same_origin({"origin": base}, base)
    assert same_origin({"referer": base + "/login"}, base)
    assert not same_origin({"origin": "https://example.org.evil.test"}, base)
    assert not same_origin({"origin": "null"}, base)
    assert not same_origin({}, base)

def test_sequence_gap_detected(client):
    db = get_db()
    db.ledger.delete_many({})
    ledger.append("test.first")
    row = db.ledger.find_one({"seq": 1})
    row["seq"] = 2
    row["hash"] = ledger.compute_hash(row)
    db.ledger.replace_one({"_id": row["_id"]}, row)
    result = ledger.verify()
    assert not result["ok"]
    assert any("Sequence discontinuity" in p["reason"] for p in result["problems"])
