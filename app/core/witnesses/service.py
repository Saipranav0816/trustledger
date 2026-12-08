"""Village witnesses: trusted local people (panchayat member, ASHA worker, teacher, SHG leader)
registered by an admin. When a beneficiary has no phone, the delivery code can go to a witness
of the same village instead. A witness is never the need's coordinator or the beneficiary."""
from datetime import datetime, timezone

from bson import ObjectId

from app.core.cases.models import Beneficiary
from app.core.ledger import service as ledger
from app.core.privacy import mask_name, mask_phone
from app.db import get_db

ROLES = ["Panchayat member", "ASHA worker", "Teacher", "SHG leader", "Other trusted person"]


class WitnessError(Exception):
    pass


def norm_village(v: str) -> str:
    return " ".join((v or "").lower().split())


def add(name: str, phone: str, role: str, village: str, user: dict) -> dict:
    try:
        b = Beneficiary(name=name, phone=phone, village=village)  # same validation as beneficiaries
    except Exception as e:
        raise WitnessError("Check the name, 10-digit phone and village.") from e
    if role not in ROLES:
        raise WitnessError("Pick a role.")
    db = get_db()
    if db.witnesses.find_one({"phone": b.phone, "active": True}):
        raise WitnessError("This phone is already registered as a witness.")
    doc = {"name": b.name, "phone": b.phone, "role": role, "village": b.village,
           "village_key": norm_village(b.village), "active": True, "added_by": user["id"],
           "added_by_name": user["name"], "at": datetime.now(timezone.utc).isoformat()}
    doc["_id"] = db.witnesses.insert_one(doc).inserted_id
    ledger.append("witness.added", col="witnesses", ref_id=doc["_id"],
                  facts={"phone": b.phone, "village_key": doc["village_key"]},
                  extra={"name": mask_name(b.name), "role": role, "village": b.village},
                  actor=ledger.actor_of(user))
    return doc


def deactivate(wid: str, user: dict) -> None:
    db = get_db()
    w = db.witnesses.find_one({"_id": ObjectId(wid)})
    if not w:
        raise WitnessError("Witness not found.")
    db.witnesses.update_one({"_id": w["_id"]}, {"$set": {"active": False}})
    ledger.append("witness.removed", extra={"name": mask_name(w["name"]), "village": w["village"]},
                  actor=ledger.actor_of(user))


def for_village(village: str) -> list[dict]:
    return list(get_db().witnesses.find({"village_key": norm_village(village), "active": True}))


def all_witnesses() -> list[dict]:
    return list(get_db().witnesses.find().sort([("active", -1), ("village_key", 1)]))


def get(wid: str) -> dict | None:
    try:
        return get_db().witnesses.find_one({"_id": ObjectId(wid)})
    except Exception:
        return None


def eligible(w: dict | None, case: dict) -> str | None:
    """Return why this witness can't confirm this case, or None if they can."""
    if not w or not w.get("active"):
        return "Witness not found or no longer active."
    if w["village_key"] != norm_village(case["beneficiary"]["village"]):
        return "Witness must be registered for the beneficiary's village."
    if w["phone"] == case["beneficiary"]["phone"]:
        return "The witness cannot be the beneficiary."
    staff = get_db().users.find_one({"_id": ObjectId(case["created_by"])}) if case.get("created_by") else None
    if staff and staff["name"].strip().lower() == w["name"].strip().lower():
        return "The witness cannot be the person who posted this need."
    return None


__all__ = ["add", "deactivate", "for_village", "all_witnesses", "get", "eligible", "mask_phone"]
