"""Rupee tracker: an animated map of one donation travelling donor -> NGO -> vendor -> village.
Each stop is stamped with its proof (payment ID, invoice, photo / delivery code) and the ledger
hash of that step; stops not reached yet are shown grey. Shown at the top of the trail page that
the receipt QR opens, and full-screen at /track/{contribution_id}. Read-only add-on.

Locations: NGO office = NGO_LAT/NGO_LNG in .env; village = the need's location (rounded to 2
decimals for privacy); the vendor has no saved location, so it is drawn between the office and
the village and labelled "approximate"."""
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from markupsafe import Markup

from app.config import get_settings
from app.core.cases import service as cases
from app.core.donations import service as donations
from app.core.ledger import service as ledger
from app.core.web import render, templates

router = APIRouter()


def stops(don: dict) -> list[dict]:
    from app.core.inventory import service as inv
    from app.core.proofs import service as proofs
    s = get_settings()
    case = cases.get(don["case_id"])
    entries = ledger.entries_for_case(case["code"])
    first = lambda ev: next((e for e in entries if e["event"] == ev), None)  # noqa: E731
    last = lambda ev: next((e for e in reversed(entries) if e["event"] == ev), None)  # noqa: E731
    paid = next((e for e in entries if e["event"] == "donation.paid"
                 and e["facts"].get("contribution_id") == don["contribution_id"]), None)
    approved = first("case.approved")
    vlat, vlng = round(case["lat"], 2), round(case["lng"], 2)
    pur = inv.purchases_for(case["code"])
    buy = last("purchase.recorded")
    photo = proofs.photos(case["code"])
    confirm = last("proof.otp_verified") or last("proof.paper_ack_uploaded")
    closed = last("case.closed")
    v = (s.ngo_lat + (vlat - s.ngo_lat) * 0.6, s.ngo_lng + (vlng - s.ngo_lng) * 0.6)
    out = [
        {"key": "donor", "label": "You", "lat": s.ngo_lat - 0.06, "lng": s.ngo_lng - 0.08,
         "title": f"You gave ₹{don['amount']} online", "proof": f"Payment {don.get('razorpay_payment_id') or ''}",
         "entry": paid, "done": bool(paid)},
        {"key": "ngo", "label": "NGO", "lat": s.ngo_lat, "lng": s.ngo_lng,
         "title": f"{s.ngo_name}: money locked to {case['code']}",
         "proof": f"Cap ₹{case.get('cap') or 0} set by admin; can only be spent on this need",
         "entry": paid if paid else approved, "done": bool(paid)},
        {"key": "vendor", "label": "Vendor", "lat": v[0], "lng": v[1],
         "title": f"Bought from {pur[-1]['vendor']} (location approximate)" if pur else "Items bought from a local vendor",
         "proof": f"Invoice {pur[-1]['invoice_no']} · ₹{pur[-1]['amount']}" if pur else "Waiting for purchase",
         "link": f"/uploads/{pur[-1]['invoice_public']}" if pur and pur[-1].get("invoice_public") else None,
         "entry": buy, "done": bool(buy)},
        {"key": "village", "label": case["beneficiary"]["village"], "lat": vlat, "lng": vlng,
         "title": f"Delivered in {case['beneficiary']['village']}" + (" · case closed" if closed else ""),
         "proof": ("Delivery confirmed" + (f" ({confirm['extra'].get('method_label')})" if confirm and confirm.get('extra', {}).get('method_label') else "")
                   + (" + geo-tagged photo" if photo else "")) if confirm else "Waiting for delivery proof",
         "link": f"/uploads/{photo[-1]['public_file']}" if photo and photo[-1].get("public_file") else None,
         "entry": closed or confirm, "done": bool(confirm)},
    ]
    for o in out:
        e = o.pop("entry")
        o["seq"], o["hash"] = (e["seq"], e["hash"]) if e else (None, "")
    return out


def _don(cid):
    don = donations.get_by_contribution(cid)
    if not don or don["status"] != "paid":
        raise HTTPException(404, "No paid donation with this Contribution ID.")
    return don


@router.get("/track/{cid}")
def track(request: Request, cid: str):
    don = _don(cid)
    return render(request, "track.html", {"don": don, "stops": stops(don), "case": cases.get(don["case_id"])})


@router.get("/api/track/{cid}")
def track_api(cid: str):
    return {"contribution_id": cid, "stops": stops(_don(cid))}


def trail_slot(request, don=None, **_):
    if not don:
        return ""
    return Markup(templates.get_template("track_map.html").render(stops=stops(don), don=don, compact=True))


def receipt_slot(request, don=None, **_):
    if not don:
        return ""
    return Markup(f'<p class="mt-3"><a class="btn-ghost" href="/track/{don["contribution_id"]}">▶ Watch my rupee travel on a map</a></p>')


def register(app):
    from app.core.web import add_template_dir, register_slot

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_slot("trail_top", trail_slot)
    register_slot("receipt", receipt_slot)
