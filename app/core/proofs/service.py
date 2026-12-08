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
from app.core.files import save_upload
from app.core.ledger import service as ledger
from app.core.privacy import mask_phone
from app.core.proofs.exif import read_exif
from app.db import get_db
from app.flags import open_flags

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
    otp = db.proofs.find_one({"case_code": case["code"], "kind": "otp", "round": r})
    invoice = db.purchases.find_one({"case_code": case["code"]})
    return {"invoice": invoice, "photo": photo, "otp": otp, "complete": bool(invoice and photo and otp)}


def _maybe_submit(case: dict, user: dict) -> None:
    case = cases.get(case["code"])
    if case["state"] == cases.ALLOCATED and status(case)["complete"]:
        cases._transition(case, cases.PROOF_SUBMITTED, user)
        ledger.append("case.proof_submitted", case_code=case["code"],
                      extra={"round": _round(case)}, actor=ledger.actor_of(user))


def upload_photo(code: str, data: bytes, filename: str, user: dict,
                 browser_lat: float | None = None, browser_lng: float | None = None) -> dict:
    case = _case_for_delivery(code)
    f = save_upload(data, filename)
    ex = read_exif(data)
    if ex["lat"] is not None:
        lat, lng, source = ex["lat"], ex["lng"], "photo EXIF"
    elif browser_lat is not None and browser_lng is not None:
        lat, lng, source = float(browser_lat), float(browser_lng), "browser location"
    else:
        raise ProofError("No location found. Allow location access in the browser or use a photo with GPS.")
    doc = {"case_code": case["code"], "case_id": case["id"], "kind": "photo", "round": _round(case),
           "file": f["file"], "public_file": f["public_file"], "sha256": f["sha256"], "lat": lat, "lng": lng, "gps_source": source,
           "taken_at": ex["taken_at"], "by": user["id"], "by_name": user["name"],
           "at": datetime.now(timezone.utc).isoformat()}
    doc["_id"] = get_db().proofs.insert_one(doc).inserted_id
    ledger.append("proof.photo_uploaded", col="proofs", ref_id=doc["_id"], case_code=case["code"],
                  facts={"sha256": f["sha256"], "lat": lat, "lng": lng},
                  extra={"gps_source": source, "taken_at": ex["taken_at"]}, actor=ledger.actor_of(user))
    events.emit("proof.photo_uploaded", {
        "case_id": case["id"], "code": case["code"], "proof_id": str(doc["_id"]), "sha256": f["sha256"],
        "file": f["file"], "lat": lat, "lng": lng, "gps_source": source, "taken_at": ex["taken_at"],
        "case_lat": case["lat"], "case_lng": case["lng"], "case_created_at": case["created_at"],
        "round": _round(case)})
    _maybe_submit(case, user)
    return doc


def _otp_hash(case_code: str, code: str) -> str:
    key = get_settings().jwt_secret.encode()
    return hmac.new(key, f"{case_code}:{code}".encode(), hashlib.sha256).hexdigest()


def send_otp(code: str, user: dict) -> None:
    case = _case_for_delivery(code)
    otp = f"{secrets.randbelow(10**6):06d}"
    now = datetime.now(timezone.utc)
    db = get_db()
    db.otps.update_many({"case_code": case["code"], "used": False}, {"$set": {"used": True}})
    db.otps.insert_one({"case_code": case["code"], "hash": _otp_hash(case["code"], otp), "tries": 0,
                        "used": False, "expires": (now + timedelta(minutes=OTP_MINUTES)).isoformat(),
                        "at": now.isoformat()})
    db.sms_inbox.insert_one({
        "to": case["beneficiary"]["phone"], "case_code": case["code"], "at": now.isoformat(),
        "text": f"TrustLedger: {case['beneficiary']['name'].split()[0]}, your items for {case['code']} "
                f"({case['title']}) are being delivered. Share code {otp} with the volunteer ONLY if you "
                f"received them. Valid {OTP_MINUTES} min.",
    })
    ledger.append("proof.otp_sent", case_code=case["code"],
                  extra={"to": mask_phone(case["beneficiary"]["phone"]), "channel": "simulated SMS"},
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
    doc = {"case_code": case["code"], "case_id": case["id"], "kind": "otp", "round": _round(case),
           "verified_at": now, "by": user["id"], "by_name": user["name"], "at": now}
    doc["_id"] = db.proofs.insert_one(doc).inserted_id
    ledger.append("proof.otp_verified", col="proofs", ref_id=doc["_id"], case_code=case["code"],
                  facts={"verified_at": now, "kind": "otp"}, extra={"round": _round(case)},
                  actor=ledger.actor_of(user))
    events.emit("proof.otp_verified", {"case_id": case["id"], "code": case["code"], "by": user["id"]})
    _maybe_submit(case, user)
    return doc


def close(code: str, user: dict) -> dict:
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
        raise ProofError(f"Closure blocked: {len(flags)} open red flag(s) — " +
                         "; ".join(f"{f['rule']}: {f['detail']}" for f in flags))
    st = status(case)
    cases._transition(case, cases.CLOSED, user, {"closed_by": user["id"], "closed_at": cases.now()})
    ledger.append("case.closed", col="cases", ref_id=case["id"], case_code=case["code"],
                  facts={"closed_by": user["id"]},
                  extra={"raised": case["raised"], "spent": case["spent"], "photo_sha256": st["photo"]["sha256"]},
                  actor=ledger.actor_of(user))
    events.emit("case.closed", {"case_id": case["id"], "code": case["code"], "by": user["id"],
                                "raised": case["raised"], "spent": case["spent"]})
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
    return list(get_db().proofs.find({"case_code": case_code, "kind": "otp"}).sort("at", 1))


def get_proof(pid: str) -> dict | None:
    try:
        return get_db().proofs.find_one({"_id": ObjectId(pid)})
    except Exception:
        return None
