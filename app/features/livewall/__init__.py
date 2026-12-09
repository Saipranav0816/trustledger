"""Live Wall: a full-screen page for the projector. It shows a big QR code; anyone (a judge)
scans it, types a first name and gives ₹100 (WALL_AMOUNT) to an open need through the normal
payment flow (the demo gateway when no Razorpay keys are set). Within about 2 seconds their
name, a map pin at the village and the new ledger hash pop up on the wall.

Guests get an ordinary donor account (created exactly like /register) so every rupee still goes
through the core donation, cap and ledger code. Own collection: wall_guests (who agreed to show
their first name). Reads donations, cases and ledger; writes core data only via the core
create_user / create_order functions, like a donor's browser would."""
import base64
import io
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse, Response

from app.config import get_settings
from app.core.auth.security import COOKIE, make_token
from app.core.cases import service as cases
from app.core.donations import service as donations
from app.core.privacy import mask_name
from app.core.web import render
from app.db import get_db

router = APIRouter()


def public_url(request: Request) -> str:
    base = get_settings().base_url.rstrip("/")
    if "localhost" in base or "127.0.0.1" in base:
        base = str(request.base_url).rstrip("/")
    return base + "/wall/give"


def featured() -> dict | None:
    s = get_settings()
    if s.wall_case:
        c = cases.get(s.wall_case)
        if c and c["state"] in cases.OPEN_FOR_DONATIONS and donations.remaining(c) >= s.wall_amount:
            return c
    open_ = [c for c in cases.list_cases({"state": {"$in": list(cases.OPEN_FOR_DONATIONS)}})
             if donations.remaining(c) >= s.wall_amount]
    return max(open_, key=donations.remaining, default=None)


@router.get("/wall")
def wall(request: Request):
    import qrcode
    url = public_url(request)
    buf = io.BytesIO()
    qrcode.make(url, border=1, box_size=10).save(buf, format="PNG")
    return render(request, "wall.html", {"url": url, "qr": base64.b64encode(buf.getvalue()).decode(),
                                          "amount": get_settings().wall_amount, "need": featured()})


@router.get("/wall/give")
def give_page(request: Request, err: str = ""):
    return render(request, "wall_give.html", {"need": featured(), "amount": get_settings().wall_amount, "error": err})


@router.post("/wall/give")
def give(request: Request, name: str = Form(""), show_name: str = Form("")):
    s = get_settings()
    need = featured()
    if not need:
        return RedirectResponse("/wall/give?err=All+needs+are+funded+right+now.+Thank+you!", status_code=303)
    user = request.state.user
    set_cookie = None
    if not user or user["role"] != "donor":
        name = " ".join(name.split())[:40]
        if len(name) < 2:
            return RedirectResponse("/wall/give?err=Please+type+your+first+name.", status_code=303)
        from app.core.auth.service import create_user
        user = create_user(name, f"guest-{secrets.token_hex(5)}@wall.trustledger", secrets.token_urlsafe(12), "donor")
        set_cookie = make_token(user["id"], "donor")
    get_db().wall_guests.update_one({"user_id": user["id"]},
                                    {"$set": {"user_id": user["id"], "first_name": user["name"].split()[0],
                                              "show_name": bool(show_name)}}, upsert=True)
    try:
        order = donations.create_order(need["code"], s.wall_amount, user)
    except donations.DonationError as e:
        return RedirectResponse("/wall/give?err=" + str(e).replace(" ", "+"), status_code=303)
    dest = f"/donate/demo/{order['order_id']}" if order["gateway"] == "demo" else f"/case/{need['code']}"
    resp = RedirectResponse(dest, status_code=303)
    if set_cookie:
        resp.set_cookie(COOKIE, set_cookie, httponly=True, samesite="lax")
    return resp


def _display_name(don, guests) -> str:
    g = guests.get(don["donor_id"])
    if g is not None:
        return g["first_name"] if g["show_name"] else "A kind guest"
    return mask_name(don["donor_name"])


@router.get("/wall/feed")
def feed():
    db = get_db()
    rows = list(db.donations.find({"status": "paid", "kind": {"$ne": "share"}, "source": {"$ne": "leftover"}}).sort("paid_at", -1).limit(12))
    guests = {g["user_id"]: g for g in db.wall_guests.find({"user_id": {"$in": [r["donor_id"] for r in rows]}})}
    out = []
    for d in rows:
        c = (cases.get(d["case_id"]) if d.get("case_id") else None) or {}
        e = db.ledger.find_one({"event": {"$in": ["donation.paid", "fund.donation_paid"]},
                                "facts.contribution_id": d["contribution_id"]}) or {}
        out.append({"cid": d["contribution_id"], "name": _display_name(d, guests), "amount": d["amount"],
                    "case_code": d.get("case_code") or "General Fund",
                    "case_title": c.get("title", "") or "Where it is needed most",
                    "village": (c.get("beneficiary") or {}).get("village", ""),
                    "lat": round(c.get("lat", 0), 2), "lng": round(c.get("lng", 0), 2),
                    "seq": e.get("seq"), "hash": e.get("hash", ""), "paid_at": d.get("paid_at", ""),
                    "wall": d["donor_id"] in guests})
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    today = list(db.donations.find({"status": "paid", "kind": {"$ne": "share"}, "source": {"$ne": "leftover"},
                                    "paid_at": {"$gte": since}}, {"amount": 1}))
    need = featured()
    return {"items": out, "count_24h": len(today), "sum_24h": sum(d["amount"] for d in today),
            "ledger_size": db.ledger.count_documents({}),
            "need": {"code": need["code"], "title": need["title"], "raised": need["raised"], "cap": need["cap"]} if need else None}


def register(app):
    from app.core.web import add_template_dir, register_nav

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Live Wall", "/wall", ("admin",))
