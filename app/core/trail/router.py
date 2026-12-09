"""Follow-my-rupee (C6): one page per Contribution ID showing every step with its ledger hash."""
from fastapi import APIRouter, HTTPException, Request

from app.core.cases import service as cases
from app.core.donations import service as donations
from app.core.ledger import service as ledger
from app.core.web import render

router = APIRouter()

STEP_TITLES = {
    "case.created": "Need posted by field coordinator",
    "case.approved": "Need approved by admin, cap set",
    "donation.paid": "Donation received",
    "purchase.recorded": "Items bought, invoice recorded",
    "stock.moved": "Stock moved",
    "proof.photo_uploaded": "Delivery photo uploaded",
    "proof.otp_sent": "Code sent to beneficiary",
    "proof.otp_verified": "Delivery confirmed with a one-time code",
    "proof.paper_ack_uploaded": "Delivery confirmed on a paper slip (admin checks by call/visit)",
    "spot_check.done": "Random spot check by an admin",
    "case.proof_submitted": "All proof submitted",
    "case.sent_back": "Proof sent back for correction",
    "flag.raised": "Red flag raised",
    "flag.resolved": "Red flag resolved",
    "case.closed": "Verified & closed by admin",
}


@router.get("/trail/{cid}")
def trail(request: Request, cid: str):
    don = donations.get_by_contribution(cid)
    if not don or don["status"] != "paid":
        raise HTTPException(404, "No paid donation with this Contribution ID.")
    if don.get("kind") == "general":  # a General Fund gift has one trail per share: listed on its receipt
        from fastapi.responses import RedirectResponse
        return RedirectResponse(f"/receipt/{cid}", status_code=303)
    case = cases.get(don["case_id"])
    steps = []
    for e in ledger.entries_for_case(case["code"]):
        if e["event"] == "donation.paid" and e["facts"].get("contribution_id") != cid:
            continue  # other donors' payments are not part of this trail
        if e["event"] == "stock.moved" and e["extra"].get("direction") == "in":
            continue
        if e["event"] not in STEP_TITLES:
            continue
        title = STEP_TITLES[e["event"]]
        if e["event"] == "donation.paid" and (e.get("extra") or {}).get("from_fund"):
            title = "Shared from the donor's General Fund gift by the NGO"
        steps.append({**e, "title": title, "mine": e["event"] == "donation.paid"})
    share = round(100 * don["amount"] / case["raised"]) if case["raised"] else 0
    from app.core.inventory import service as inv
    from app.core.proofs import service as proofs
    return render(request, "trail.html", {
        "don": don, "case": case, "steps": steps, "share": share, "labels": cases.STATE_LABEL,
        "purchases": inv.purchases_for(case["code"]), "photos": proofs.photos(case["code"]),
        "verify": ledger.verify()})
