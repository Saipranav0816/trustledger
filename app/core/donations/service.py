"""Step 3 · Donate. Earmarked donations through Razorpay TEST MODE.

1. create_order(): checks the case is open and the amount fits under the cap,
   then creates a Razorpay order (amount in paise).
2. The browser opens Razorpay Checkout with the test Key ID.
3. confirm_payment(): checks HMAC_SHA256(order_id|payment_id, key_secret) == signature.
   Only then is the donation marked paid, the case total raised, and the ledger written.
Without Razorpay keys (PAYMENT_MODE=auto) the built-in DEMO gateway is used instead. It is
labelled "Demo payment · no real money" everywhere. The demo gateway is a stand-in for
Razorpay: it creates the order locally and signs order_id|payment_id with a server-side
demo secret, then the SAME verify path runs (signature check, cap re-check, ledger,
receipt). Adding real test keys to .env switches back to Razorpay automatically.
"""
import hashlib
import hmac
import secrets

from bson import ObjectId

from app import events
from app.config import get_settings
from app.core.cases import service as cases
from app.core.ledger import service as ledger
from app.db import get_db

MIN_AMOUNT = 10
GENERAL_MAX = 100000


class DonationError(Exception):
    pass


def keys_configured() -> bool:
    s = get_settings()
    return bool(s.razorpay_key_id and s.razorpay_key_secret)


def gateway() -> str:
    """'razorpay', 'demo', or '' (Razorpay forced but keys missing)."""
    mode = get_settings().payment_mode.lower()
    if mode == "demo":
        return "demo"
    if mode == "razorpay":
        return "razorpay" if keys_configured() else ""
    return "razorpay" if keys_configured() else "demo"


def _secret(gw: str) -> bytes:
    if gw == "demo":  # server-side only; derived so it never needs configuring
        return hashlib.sha256(("demo-gateway|" + get_settings().jwt_secret).encode()).hexdigest().encode()
    return get_settings().razorpay_key_secret.encode()


def demo_sign(order_id: str, payment_id: str) -> str:
    return hmac.new(_secret("demo"), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


def remaining(case: dict) -> int:
    return max(int(case.get("cap") or 0) - int(case.get("raised") or 0), 0)


def _razorpay_create_order(amount_paise: int, receipt: str, notes: dict) -> dict:
    """Separate function so tests can replace it (no network in tests)."""
    import razorpay

    s = get_settings()
    client = razorpay.Client(auth=(s.razorpay_key_id, s.razorpay_key_secret))
    return client.order.create({"amount": amount_paise, "currency": "INR", "receipt": receipt,
                                "notes": notes, "payment_capture": 1})


def create_order(case_code: str, amount: int, donor: dict, force_gateway: str | None = None) -> dict:
    gw = force_gateway or gateway()  # force_gateway="demo" is used only by the demo-data seeder
    if not gw:
        raise DonationError("Razorpay test keys are not configured on this server.")
    case = cases.get(case_code)
    if not case or case["state"] not in cases.OPEN_FOR_DONATIONS:
        raise DonationError("This need is not open for donations.")
    amount = int(amount)
    if amount < MIN_AMOUNT:
        raise DonationError(f"Minimum donation is ₹{int(MIN_AMOUNT or 0):,}.")
    left = remaining(case)
    if amount > left:
        raise DonationError(f"Only ₹{int(left or 0):,} is still needed for this need. Please give ₹{int(left or 0):,} or less.")
    contribution_id = "CN-" + secrets.token_hex(4).upper()
    if gw == "razorpay":
        order = _razorpay_create_order(amount * 100, contribution_id,
                                       {"case": case["code"], "contribution_id": contribution_id})
    else:
        order = {"id": "order_demo_" + secrets.token_hex(7)}
    get_db().donations.insert_one({
        "contribution_id": contribution_id,
        "donor_id": donor["id"],
        "donor_name": donor["name"],
        "donor_email": donor["email"],
        "case_id": case["id"],
        "case_code": case["code"],
        "amount": amount,
        "razorpay_order_id": order["id"],
        "razorpay_payment_id": None,
        "status": "created",
        "gateway": gw,
        "created_at": cases.now(),
    })
    s = get_settings()
    return {"order_id": order["id"], "gateway": gw, "key_id": s.razorpay_key_id if gw == "razorpay" else "", "amount_paise": amount * 100,
            "contribution_id": contribution_id, "case_code": case["code"], "case_title": case["title"],
            "donor_name": donor["name"], "donor_email": donor["email"]}


def create_general_order(amount: int, donor: dict, force_gateway: str | None = None) -> dict:
    """General Fund gift: the donor does not pick a need; an admin later shares it out to
    approved needs (app/core/fund). Same gateway, signature and ledger path as a normal gift."""
    gw = force_gateway or gateway()
    if not gw:
        raise DonationError("Payments are not set up on this server.")
    amount = int(amount)
    if amount < MIN_AMOUNT:
        raise DonationError(f"Minimum donation is ₹{int(MIN_AMOUNT or 0):,}.")
    if amount > GENERAL_MAX:
        raise DonationError(f"Please give ₹{GENERAL_MAX:,} or less at a time.")
    contribution_id = "CN-" + secrets.token_hex(4).upper()
    if gw == "razorpay":
        order = _razorpay_create_order(amount * 100, contribution_id,
                                       {"fund": "general", "contribution_id": contribution_id})
    else:
        order = {"id": "order_demo_" + secrets.token_hex(7)}
    get_db().donations.insert_one({
        "contribution_id": contribution_id, "kind": "general",
        "donor_id": donor["id"], "donor_name": donor["name"], "donor_email": donor["email"],
        "case_id": None, "case_code": None, "amount": amount, "allocated": 0,
        "razorpay_order_id": order["id"], "razorpay_payment_id": None,
        "status": "created", "gateway": gw, "created_at": cases.now(),
    })
    s = get_settings()
    return {"order_id": order["id"], "gateway": gw, "key_id": s.razorpay_key_id if gw == "razorpay" else "",
            "amount_paise": amount * 100, "contribution_id": contribution_id, "case_code": "General Fund",
            "case_title": "where it is needed most", "donor_name": donor["name"], "donor_email": donor["email"]}


def _confirm_general(don: dict, payment_id: str, donor: dict | None) -> dict:
    db = get_db()
    paid_at = cases.now()
    db.donations.update_one({"_id": don["_id"]}, {"$set": {
        "status": "paid", "razorpay_payment_id": payment_id, "paid_at": paid_at}})
    ledger.append("fund.donation_paid", col="donations", ref_id=don["_id"], case_code=None,
                  facts={"amount": don["amount"], "contribution_id": don["contribution_id"],
                         "kind": "general", "razorpay_payment_id": payment_id, "status": "paid"},
                  extra={"gateway": "razorpay-test" if don.get("gateway") == "razorpay" else "demo (no real money)",
                         "note": "General Fund: an admin will lock it to approved needs"},
                  actor=ledger.actor_of(donor))
    return db.donations.find_one({"_id": don["_id"]})


def verify_signature(order_id: str, payment_id: str, signature: str, gw: str = "razorpay") -> bool:
    expected = hmac.new(_secret(gw), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")


def confirm_payment(order_id: str, payment_id: str, signature: str, donor: dict | None = None) -> dict:
    db = get_db()
    don = db.donations.find_one({"razorpay_order_id": order_id})
    if not don:
        raise DonationError("Unknown order.")
    if don["status"] == "paid":
        return don  # already confirmed (double submit)
    gw = don.get("gateway", "razorpay")
    if donor and don["donor_id"] != donor["id"]:
        raise DonationError("This order belongs to another donor.")
    if not verify_signature(order_id, payment_id, signature, gw):
        db.donations.update_one({"_id": don["_id"]}, {"$set": {"status": "failed", "fail_reason": "bad signature"}})
        ledger.append("donation.signature_rejected", case_code=don.get("case_code"),
                      extra={"contribution_id": don["contribution_id"]}, actor=ledger.actor_of(donor))
        raise DonationError("Payment signature check failed. The donation was NOT recorded.")
    if don.get("kind") == "general":
        return _confirm_general(don, payment_id, donor)
    case = cases.get(don["case_id"])
    amount = don["amount"]
    # atomic cap check: only add if it still fits under the cap
    res = db.cases.update_one(
        {"_id": ObjectId(case["id"]), "raised": case["raised"],
         "state": {"$in": list(cases.OPEN_FOR_DONATIONS)}},
        {"$inc": {"raised": amount}})
    if res.modified_count != 1 or case["raised"] + amount > (case["cap"] or 0):
        if res.modified_count == 1:
            db.cases.update_one({"_id": ObjectId(case["id"])}, {"$inc": {"raised": -amount}})
        db.donations.update_one({"_id": don["_id"]}, {"$set": {
            "status": "refund_due", "razorpay_payment_id": payment_id}})
        raise DonationError("This need was fully funded while you were paying. Your payment is marked for refund.")
    paid_at = cases.now()
    db.donations.update_one({"_id": don["_id"]}, {"$set": {
        "status": "paid", "razorpay_payment_id": payment_id, "paid_at": paid_at}})
    if case["state"] == cases.APPROVED:
        case["raised"] += amount
        cases._transition(case, cases.FUNDING, donor)
    ledger.append("donation.paid", col="donations", ref_id=don["_id"], case_code=don["case_code"],
                  facts={"amount": amount, "contribution_id": don["contribution_id"],
                         "case_id": don["case_id"], "razorpay_payment_id": payment_id, "status": "paid"},
                  extra={"gateway": "razorpay-test" if gw == "razorpay" else "demo (no real money)"}, actor=ledger.actor_of(donor))
    events.emit("donation.paid", {"case_id": don["case_id"], "code": don["case_code"],
                                  "contribution_id": don["contribution_id"], "amount": amount,
                                  "donor_id": don["donor_id"]})
    return db.donations.find_one({"_id": don["_id"]})


def mark_failed(order_id: str, reason: str) -> None:
    get_db().donations.update_one({"razorpay_order_id": order_id, "status": "created"},
                                  {"$set": {"status": "failed", "fail_reason": reason[:200]}})


def get_by_contribution(cid: str) -> dict | None:
    return get_db().donations.find_one({"contribution_id": cid})


def for_donor(donor_id: str) -> list[dict]:
    return list(get_db().donations.find({"donor_id": donor_id, "status": {"$ne": "created"}}).sort("created_at", -1))


def given_query(extra: dict | None = None) -> dict:
    """Paid gifts as donors made them: direct + General Fund gifts, NOT the fund shares
    (shares are the same money moved on to a need; counting them too would double it)."""
    return {"status": "paid", "kind": {"$ne": "share"}, **(extra or {})}


def at_needs_query(extra: dict | None = None) -> dict:
    """Paid money sitting on needs: direct gifts + fund shares, NOT the unshared fund gifts."""
    return {"status": "paid", "kind": {"$ne": "general"}, **(extra or {})}


def for_case(case_id: str) -> list[dict]:
    return list(get_db().donations.find({"case_id": case_id, "status": "paid"}).sort("paid_at", 1))
