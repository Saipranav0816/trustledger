"""Personal digital signatures (T2). Each staff member gets an Ed25519 key pair. Approvals,
purchases and closures they make are signed: the signature covers the ledger entry's hash, so
each decision is provably tied to one person. Stored in the optional `sig` field of the ledger
entry, which is NOT part of the hash (so the core chain works the same with this add-on off).
Private keys are stored encrypted with a key derived from JWT_SECRET (own collection signing_keys).
"""
import base64
import hashlib
from datetime import datetime, timezone

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from fastapi import APIRouter, Request
from markupsafe import Markup, escape

from app import events
from app.config import get_settings
from app.core.web import render
from app.db import get_db

SIGNED_EVENTS = {"case.approved", "case.rejected", "purchase.recorded", "case.closed", "case.sent_back",
                 "flag.resolved", "proof.otp_verified", "proof.photo_uploaded"}
router = APIRouter()


def _fernet() -> Fernet:
    key = hashlib.sha256(("signatures|" + (get_settings().signing_encryption_secret or get_settings().jwt_secret)).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def key_for(user: dict) -> tuple[Ed25519PrivateKey, str]:
    db = get_db()
    row = db.signing_keys.find_one({"user_id": str(user["_id"])})
    if row:
        raw = _fernet().decrypt(row["private_enc"].encode())
        return Ed25519PrivateKey.from_private_bytes(raw), row["public_key"]
    priv = Ed25519PrivateKey.generate()
    raw = priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    db.signing_keys.insert_one({"user_id": str(user["_id"]), "email": user["email"], "name": user["name"],
                                "public_key": pub, "private_enc": _fernet().encrypt(raw).decode(),
                                "at": datetime.now(timezone.utc).isoformat()})
    return priv, pub


def on_ledger(entry: dict):
    if entry["event"] not in SIGNED_EVENTS or " (" not in entry["actor"]:
        return
    email = entry["actor"].split(" (")[0]
    user = get_db().users.find_one({"email": email})
    if not user or user["role"] not in ("admin", "coordinator"):
        return
    priv, pub = key_for(user)
    sig = priv.sign(entry["hash"].encode()).hex()
    get_db().ledger.update_one({"seq": entry["seq"]}, {"$set": {"sig": {
        "by": user["email"], "name": user["name"], "public_key": pub, "signature": sig}}})


def verify_all() -> dict:
    db = get_db()
    keys = {k["email"]: k["public_key"] for k in db.signing_keys.find()}
    first = db.signing_keys.find_one(sort=[("at", 1)])
    staff = {u["email"] for u in db.users.find({"role": {"$in": ["admin", "coordinator"]}})}
    missing = []
    if first:  # entries made by staff after signing started must carry a signature
        for e in db.ledger.find({"event": {"$in": list(SIGNED_EVENTS)}, "sig": {"$exists": False},
                                 "at": {"$gte": first["at"]}}).sort("seq", 1):
            if e["actor"].split(" (")[0] in staff:
                missing.append(e["seq"])
    ok, bad = 0, []
    for e in db.ledger.find({"sig": {"$exists": True}}).sort("seq", 1):
        s = e["sig"]
        try:
            if keys.get(s["by"]) != s["public_key"]:
                raise ValueError("unknown key")
            Ed25519PublicKey.from_public_bytes(bytes.fromhex(s["public_key"])).verify(
                bytes.fromhex(s["signature"]), e["hash"].encode())
            ok += 1
        except Exception:
            bad.append(e["seq"])
    bad = sorted(set(bad + missing))
    return {"ok": ok, "bad": bad, "missing": missing, "keys": len(keys)}


@router.get("/signatures")
def page(request: Request):
    db = get_db()
    return render(request, "signatures.html", {"v": verify_all(),
                                               "keys": list(db.signing_keys.find({}, {"private_enc": 0})),
                                               "rows": list(db.ledger.find({"sig": {"$exists": True}}).sort("seq", -1).limit(50))})


def ledger_slot(request, result=None, **_):
    if not result:
        return ""
    v = verify_all()
    cls = "ok" if not v["bad"] else "bad"
    msg = (f"✓ {v['ok']} decisions carry a valid personal signature" if not v["bad"]
           else f"✗ Invalid or missing signature on entries {', '.join('#' + str(x) for x in v['bad'])}")
    return Markup(f'<div class="border-2 p-2 mb-3 {cls}"><b>Signatures:</b> {escape(msg)} · <a class="underline" href="/signatures">details</a></div>')


def register(app):
    from pathlib import Path

    from app.core.web import add_template_dir, register_slot

    events.on("ledger.appended")(on_ledger)
    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_slot("ledger_top", ledger_slot)
