from app.core.ledger import service as ledger
from app.db import get_db
from tests.conftest import loc


def test_demo_data_and_tamper_tools(client, as_role, monkeypatch):
    from app.demo import seed_demo
    from app.features import load_features
    load_features(client.app, ["redflags"])
    assert seed_demo() is True and seed_demo() is False
    states = [c["state"] for c in get_db().cases.find().sort("code", 1)]
    assert states == ["CLOSED", "CLOSED", "PROOF_SUBMITTED", "PROOF_SUBMITTED", "ALLOCATED", "FUNDING",
                      "APPROVED", "PENDING", "PENDING"]
    assert {f["rule"] for f in get_db().flags.find()} == {"PHOTO_FAR_FROM_SITE", "DUPLICATE_BENEFICIARY"}
    assert ledger.verify()["ok"]
    a = as_role("admin")
    assert a.get("/admin/demo-tools").status_code == 200
    r = a.post("/admin/demo-tools/donation", follow_redirects=False)
    assert loc(r) == "/ledger?verify=1"
    assert "TAMPERING DETECTED" in a.get("/ledger?verify=1").text
    a.post("/admin/demo-tools/undo")
    assert ledger.verify()["ok"]
    a.post("/admin/demo-tools/ledger")
    assert ledger.verify()["broken_at"] is not None
    a.post("/admin/demo-tools/undo")
    assert ledger.verify()["ok"]
    assert as_role("donor").get("/admin/demo-tools").status_code == 403


def test_demo_tools_off(client, as_role, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "demo_tools", False)
    assert as_role("admin").get("/admin/demo-tools").status_code == 404
