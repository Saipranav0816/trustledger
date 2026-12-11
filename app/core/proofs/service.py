"""Step 4b/5 · Deliver and Close. Proof-before-closure.

A case reaches PROOF_SUBMITTED only when all three proofs exist for the current round:
  1. vendor invoice (recorded with the purchase in Stage 4),
  2. delivery photo (GPS from EXIF, else from the browser),
  3. beneficiary OTP confirmation (the beneficiary, not the coordinator, holds the code).
Admin then verifies and closes (VERIFIED & CLOSED) or sends it back (ALLOCATED, new round).
Closing is refused while the case has an open red flag.
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app import events
from app.config import get_settings
from app.core.cases import service as cases
from app.core.files import save_upload, FileError
from app.core.ledger import service as ledger
from app.core.privacy import mask_phone
from app.core.proofs.exif import read_exif
from app.db import get_db
from app.flags import open_flags, raise_flag

# How the beneficiary confirmed delivery (the "proof ladder"), strongest first.
METHODS = {
    "beneficiary": "Code to beneficiary's (or family) phone",
    "witness": "Code to a registered village witness",
    "paper": "Paper slip with thumb impression / signature (low proof)",
}

OTP_MINUTES = 10
OTP_MAX_TRIES = 5


class ProofError(Exception):
    pass


def _round(case) -> int:
    return int(case.get("proof_round") or 1)


def _case_for_delivery(code: str) -> dict:
    case = cases.get(code)
    if not case:
        raise ProofError("Case not found")
    if case["state"] != cases.ALLOCATED:
        raise ProofError(f"Delivery proof is collected only after items are bought (case is {cases.STATE_LABEL[case['state']]}).")
    return case


def status(case: dict) -> dict:
    db = get_db()
    r = _round(case)
    photo = db.proofs.find_one({"case_code": case["code"], "kind": "photo", "round": r}, sort=[("at", -1)])
    confirm = db.proofs.find_one({"case_code": case["code"], "kind": {"$in": ["otp", "ack"]}, "round": r},
                                 sort=[("at", -1)])
    invoice = db.purchases.find_one({"case_code": case["code"]})
    return {"invoice": invoice, "photo": photo, "otp": confirm, "confirm": confirm,
            "complete": bool(invoice and photo and confirm)}


def _maybe_submit(case: dict, user: dict) -> None:
    case = cases.get(case["code"])
    if case["state"] == cases.ALLOCATED and status(case)["complete"]:
        cases._transition(case, cases.PROOF_SUBMITTED, user)
        ledger.append("case.proof_submitted", case_code=case["code"],
                      extra={"round": _round(case)}, actor=ledger.actor_of(user))


def upload_photo(code: str, data: bytes, filename: str, user: dict,
                 browser_lat: float | None = None, browser_lng: float | None = None, *, capture_source: str = "file-or-camera-picker") -> dict:
    case = _case_for_delivery(code)
    if not (filename or "").lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        raise FileError("Delivery evidence must be a valid image.")
    f = save_upload(data, filename)
    capture_source = "in-app-camera-reported" if capture_source == "in-app-camera-reported" else "file-or-camera-picker"
    ex = read_exif(data)
    if ex["lat"] is not None:
        lat, lng, source = ex["lat"], ex["lng"], "photo EXIF"
    elif browser_lat is not None and browser_lng is not None:
        lat, lng, source = float(browser_lat), float(browser_lng), "browser location"
    else:
        raise ProofError("No location found. Allow location access in the browser or use a photo with GPS.")
    doc = {"case_code": case["code"], "case_id": case["id"], "kind": "photo", "round": _round(case),
           "file": f["file"], "public_file": f["public_file"], "sha256": f["sha256"], "lat": lat, "lng": lng, "gps_source": source,
           "taken_at": ex["taken_at"], "capture_source": capture_source, "by": user["id"], "by_name": user["name"],
           "at": datetime.now(timezone.utc).isoformat()}
    doc["_id"] = get_db().proofs.insert_one(doc).inserted_id
    ledger.append("proof.photo_uploaded", col="proofs", ref_id=doc["_id"], case_code=case["code"],
                  facts={"sha256": f["sha256"], "lat": lat, "lng": lng},
                  extra={"gps_source": source, "taken_at": ex["taken_at"], "capture_source": capture_source}, actor=ledger.actor_of(user))
    events.emit("proof.photo_uploaded", {
        "case_id": case["id"], "code": case["code"], "proof_id": str(doc["_id"]), "sha256": f["sha256"],
        "file": f["file"], "lat": lat, "lng": lng, "gps_source": source, "taken_at": ex["taken_at"],
        "case_lat": case["lat"], "case_lng": case["lng"], "case_created_at": case["created_at"],
        "round": _round(case)})
    _maybe_submit(case, user)
    return doc


def send_sms(to: str, text: str, case_code: str) -> None:
    """MOCK: the only place an SMS is "sent". It is saved to the `sms_inbox` collection and
    shown on /sms-inbox (labelled simulated). To use a real SMS provider, send here instead
    (see docs/04_MOCKS_AND_CONFIG.md)."""
    get_db().sms_inbox.insert_one({"to": to, "case_code": case_code, "text": text,
                                   "at": datetime.now(timezone.utc).isoformat()})


def _otp_hash(case_code: str, code: str) -> str:
    key = get_settings().jwt_secret.encode()
    return hmac.new(key, f"{case_code}:{code}".encode(), hashlib.sha256).hexdigest()


def send_otp(code: str, user: dict, method: str = "beneficiary", witness_id: str | None = None) -> None:
    from app.core.witnesses import service as witnesses

    case = _case_for_delivery(code)
    if method == "witness":
        w = witnesses.get(witness_id or "")
        why = witnesses.eligible(w, case)
        if why:
            raise ProofError(why)
        to, who = w["phone"], f"{w['name'].split()[0]} ({w['role']})"
        text_for = lambda otp: (f"TrustLedger: {who}, please visit {case['beneficiary']['name']} in {case['beneficiary']['village']} "
                                f"and check the items for {case['code']} ({case['title']}) arrived. Share code {otp} with the "
                                f"volunteer ONLY if you saw them received. Valid {OTP_MINUTES} min.")
    elif method == "beneficiary":
        w, to = None, case["beneficiary"]["phone"]
        text_for = lambda otp: (f"TrustLedger: {case['beneficiary']['name'].split()[0]}, your items for {case['code']} "
                                f"({case['title']}) are being delivered. Share code {otp} with the volunteer ONLY if you "
                                f"received them. Valid {OTP_MINUTES} min.")
    else:
        raise ProofError("Unknown confirmation method.")
    otp = f"{secrets.randbelow(10**6):06d}"
    now = datetime.now(timezone.utc)
    db = get_db()
    db.otps.update_many({"case_code": case["code"], "used": False}, {"$set": {"used": True}})
    db.otps.insert_one({"case_code": case["code"], "hash": _otp_hash(case["code"], otp), "tries": 0,
                        "method": method, "witness_id": str(w["_id"]) if w else None, "used": False, "expires": (now + timedelta(minutes=OTP_MINUTES)).isoformat(),
                        "at": now.isoformat()})
    send_sms(to, text_for(otp), case["code"])
    ledger.append("proof.otp_sent", case_code=case["code"],
                  extra={"to": mask_phone(to), "method": method, "channel": "simulated SMS"},
                  actor=ledger.actor_of(user))


def verify_otp(code: str, otp: str, user: dict) -> dict:
    case = _case_for_delivery(code)
    db = get_db()
    rec = db.otps.find_one({"case_code": case["code"], "used": False}, sort=[("at", -1)])
    if not rec:
        raise ProofError("No active code. Press 'Send code to beneficiary' first.")
    if datetime.fromisoformat(rec["expires"]) < datetime.now(timezone.utc):
        raise ProofError("Code expired. Send a new one.")
    if rec["tries"] >= OTP_MAX_TRIES:
        raise ProofError("Too many wrong tries. Send a new code.")
    if not hmac.compare_digest(rec["hash"], _otp_hash(case["code"], (otp or "").strip())):
        db.otps.update_one({"_id": rec["_id"]}, {"$inc": {"tries": 1}})
        raise ProofError("Wrong code.")
    db.otps.update_one({"_id": rec["_id"]}, {"$set": {"used": True}})
    now = datetime.now(timezone.utc).isoformat()
    method = rec.get("method", "beneficiary")
    witness = None
    if method == "witness":
        from app.core.privacy import mask_name
        from app.core.witnesses import service as witnesses
        w = witnesses.get(rec.get("witness_id") or "")
        witness = {"id": rec.get("witness_id"), "name": mask_name(w["name"]) if w else "", "role": w["role"] if w else ""}
    doc = {"case_code": case["code"], "case_id": case["id"], "kind": "otp", "method": method, "witness": witness,
           "round": _round(case), "verified_at": now, "by": user["id"], "by_name": user["name"], "at": now}
    doc["_id"] = db.proofs.insert_one(doc).inserted_id
    ledger.append("proof.otp_verified", col="proofs", ref_id=doc["_id"], case_code=case["code"],
                  facts={"verified_at": now, "kind": "otp", "method": method},
                  extra={"round": _round(case), "method_label": METHODS[method],
                         **({"witness": f"{witness['name']} ({witness['role']})"} if witness else {})},
                  actor=ledger.actor_of(user))
    events.emit("proof.otp_verified", {"case_id": case["id"], "code": case["code"], "by": user["id"],
                                       "method": method})
    _maybe_submit(case, user)
    return doc


def upload_paper_ack(code: str, data: bytes, filename: str, user: dict, note: str = "") -> dict:
    """Last resort when there is no phone at all: a photo of a paper slip with the beneficiary's
    thumb impression or signature, held next to the person and the items. Accepted, but it raises
    a yellow LOW_PROOF flag so an admin must call or visit before the case can close."""
    case = _case_for_delivery(code)
    f = save_upload(data, filename)
    now = datetime.now(timezone.utc).isoformat()
    doc = {"case_code": case["code"], "case_id": case["id"], "kind": "ack", "method": "paper",
           "round": _round(case), "file": f["file"], "public_file": f["public_file"], "sha256": f["sha256"],
           "note": (note or "").strip()[:300], "verified_at": now, "by": user["id"], "by_name": user["name"], "at": now}
    doc["_id"] = get_db().proofs.insert_one(doc).inserted_id
    ledger.append("proof.paper_ack_uploaded", col="proofs", ref_id=doc["_id"], case_code=case["code"],
                  facts={"sha256": f["sha256"], "kind": "ack", "method": "paper"},
                  extra={"round": _round(case), "method_label": METHODS["paper"]}, actor=ledger.actor_of(user))
    raise_flag(case["id"], "LOW_PROOF",
               "Confirmed with a paper slip only (no phone code). An admin must call or visit and write what they found.",
               actor="system:core", severity="yellow")
    events.emit("proof.otp_verified", {"case_id": case["id"], "code": case["code"], "by": user["id"], "method": "paper"})
    _maybe_submit(case, user)
    return doc


def checks(case: dict, user: dict | None = None) -> list[dict]:
    """Automatic checks shown to the admin as a traffic light (green / amber / red)."""
    from app.core.geo import km_between

    st = status(case)
    out = []
    spent, est = case.get("spent", 0), case.get("estimate", 0)
    if st["invoice"]:
        level = "green" if spent <= est else ("amber" if spent <= est * 1.1 else "red")
        out.append({"name": "Invoice vs estimate", "level": level,
                    "detail": f"spent ₹{int(spent or 0):,} of ₹{int(est or 0):,} estimate" + ("" if level == "green" else " (over estimate)")})
    else:
        out.append({"name": "Invoice", "level": "red", "detail": "missing"})
    if st["photo"]:
        km = km_between(st["photo"]["lat"], st["photo"]["lng"], case["lat"], case["lng"])
        level = "green" if km <= 1 else ("amber" if km <= 5 else "red")
        out.append({"name": "Photo location", "level": level, "detail": f"{km:.1f} km from the need ({st['photo']['gps_source']})"})
    else:
        out.append({"name": "Delivery photo", "level": "red", "detail": "missing"})
    c = st["confirm"]
    if c:
        m = c.get("method", "beneficiary")
        out.append({"name": "Confirmation", "level": {"beneficiary": "green", "witness": "amber"}.get(m, "red"),
                    "detail": METHODS.get(m, m)})
    else:
        out.append({"name": "Confirmation", "level": "red", "detail": "missing"})
    n = len(open_flags(case["id"]))
    out.append({"name": "Open flags", "level": "green" if not n else "red", "detail": "none" if not n else f"{n} open"})
    if user and case.get("created_by") == user["id"]:
        out.append({"name": "Separation of duties", "level": "red", "detail": "you posted this need; another admin must close it"})
    return out


def is_clean(case: dict, user: dict | None = None) -> bool:
    return all(c["level"] == "green" for c in checks(case, user))


def close_all_clean(user: dict) -> tuple[list[str], list[str]]:
    """Close every PROOF_SUBMITTED case whose checks are all green. Each close is a normal,
    separately ledgered close. Returns (closed codes, skipped codes)."""
    done, skipped = [], []
    for case in cases.list_cases({"state": cases.PROOF_SUBMITTED}):
        if is_clean(case, user):
            try:
                close(case["code"], user, batch=True)
                done.append(case["code"])
            except ProofError:
                skipped.append(case["code"])
        else:
            skipped.append(case["code"])
    return done, skipped


def spot_check_done(code: str, outcome: str, note: str, user: dict) -> dict:
    case = cases.get(code)
    if not case or (case.get("spot_check") or {}).get("status") != "due":
        raise ProofError("No spot check is due for this case.")
    note = (note or "").strip()
    if len(note) < 10:
        raise ProofError("Write what you found on the call or visit (at least 10 characters).")
    if outcome not in ("ok", "problem"):
        raise ProofError("Pick an outcome.")
    get_db().cases.update_one({"_id": ObjectId(case["id"])}, {"$set": {"spot_check": {
        "status": "done", "outcome": outcome, "note": note, "by": user["id"], "by_name": user["name"],
        "at": cases.now(), "picked_at": case["spot_check"].get("picked_at")}}})
    ledger.append("spot_check.done", case_code=case["code"], extra={"outcome": outcome, "note": note},
                  actor=ledger.actor_of(user))
    if outcome == "problem":
        raise_flag(case["id"], "SPOT_CHECK_PROBLEM", f"Spot check found a problem: {note}", actor=ledger.actor_of(user))
    return case


def close(code: str, user: dict, batch: bool = False) -> dict:
    case = cases.get(code)
    if not case:
        raise ProofError("Case not found")
    if case["state"] != cases.PROOF_SUBMITTED:
        raise ProofError("Closure blocked: invoice, delivery photo and beneficiary OTP must all be submitted first.")
    if not status(case)["complete"]:
        raise ProofError("Closure blocked: a proof is missing.")
    if case["created_by"] == user["id"]:
        raise ProofError("Separation of duties: you cannot verify a need you posted yourself.")
    flags = open_flags(case["id"])
    if flags:
        raise ProofError(f"Closure blocked: {len(flags)} open red flag{"" if len(flags) == 1 else "s"} — " +
                         "; ".join(f"{f['rule']}: {f['detail']}" for f in flags))
    st = status(case)
    # system-picked random spot check (about 1 in 10): the admin cannot choose or skip it
    picked = secrets.randbelow(10_000) < int(get_settings().spot_check_rate * 10_000)
    extra_fields = {"closed_by": user["id"], "closed_at": cases.now()}
    if picked:
        extra_fields["spot_check"] = {"status": "due", "picked_at": cases.now()}
    cases._transition(case, cases.CLOSED, user, extra_fields)
    ledger.append("case.closed", col="cases", ref_id=case["id"], case_code=case["code"],
                  facts={"closed_by": user["id"]},
                  extra={"raised": case["raised"], "spent": case["spent"], "photo_sha256": st["photo"]["sha256"],
                         "confirmation": (st["confirm"] or {}).get("method", "beneficiary"),
                         "spot_check": picked, "batch": batch},
                  actor=ledger.actor_of(user))
    events.emit("case.closed", {"case_id": case["id"], "code": case["code"], "by": user["id"],
                                "raised": case["raised"], "spent": case["spent"]})
    from app.core.fund import service as fund
    fund.move_leftover(case, user)  # unspent money goes to the General Fund (team decision, 9 Dec)
    return case


def send_back(code: str, reason: str, user: dict) -> dict:
    case = cases.get(code)
    if not case or case["state"] != cases.PROOF_SUBMITTED:
        raise ProofError("Only cases with submitted proof can be sent back.")
    reason = (reason or "").strip()
    if len(reason) < 5:
        raise ProofError("Say what is wrong with the proof (at least 5 characters).")
    new_round = _round(case) + 1
    cases._transition(case, cases.ALLOCATED, user, {"proof_round": new_round, "sent_back_reason": reason,
                                                    "sent_back_at": cases.now(), "sent_back_by": user["name"]})
    ledger.append("case.sent_back", case_code=case["code"], extra={"reason": reason, "new_round": new_round},
                  actor=ledger.actor_of(user))
    events.emit("case.sent_back", {"case_id": case["id"], "code": case["code"], "reason": reason, "by": user["id"]})
    return case


def sms_inbox(limit: int = 30) -> list[dict]:
    return list(get_db().sms_inbox.find().sort("at", -1).limit(limit))


def photos(case_code: str) -> list[dict]:
    return list(get_db().proofs.find({"case_code": case_code, "kind": "photo"}).sort("at", 1))


def otps_verified(case_code: str) -> list[dict]:
    return list(get_db().proofs.find({"case_code": case_code, "kind": {"$in": ["otp", "ack"]}}).sort("at", 1))


def get_proof(pid: str) -> dict | None:
    try:
        return get_db().proofs.find_one({"_id": ObjectId(pid)})
    except Exception:
        return None
