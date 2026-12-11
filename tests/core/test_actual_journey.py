"""Actual contribution presentation uses ledger/case events, not invented progress."""
from app.db import get_db


def test_funded_contribution_has_pending_delivery_and_impact(funded_case, as_role):
    contribution = get_db().donations.find_one({"status": "paid"})
    assert contribution is not None
    donor = as_role("donor")
    response = donor.get("/trail/" + contribution["contribution_id"])
    assert response.status_code == 200
    assert 'id="tl-real-journey-title"' in response.text
    assert 'data-actual-stage="1" data-status="recorded"' in response.text
    assert 'data-actual-stage="4" data-status="pending"' in response.text
    assert 'data-actual-stage="8" data-status="pending"' in response.text
    assert "ledger does not prove a purchase" in response.text
