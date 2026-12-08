from app import events
from app.db import get_db
from tests.conftest import deliver_all


def test_core_emits_contract_events_and_survives_broken_listener(as_role, bought_case):
    seen = []
    for name in events.EVENT_NAMES:
        events.on(name)(lambda d, n=name: seen.append(n))

    @events.on("proof.otp_verified")
    def broken(_):
        raise RuntimeError("add-on bug")

    try:
        case = deliver_all(as_role, bought_case["code"])
        c = as_role("admin")
        c.post(f"/admin/review/{case['code']}/close")
    finally:
        events.clear()
    assert get_db().cases.find_one({"_id": case["_id"]})["state"] == "CLOSED"
    for name in ["proof.photo_uploaded", "proof.otp_verified", "case.closed", "ledger.appended"]:
        assert name in seen, name
    assert get_db().feature_errors.find_one({"event": "proof.otp_verified"})
