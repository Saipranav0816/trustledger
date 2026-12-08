"""raise_flag(): the ONE function add-ons may call to write core data.

A flag is a written warning on a case (e.g. "photo taken 18 km from the village").
While any flag on a case is open, the case cannot be closed. Resolving needs a
written note by an admin, and both raising and resolving go on the ledger.
"""
from datetime import datetime, timezone

from bson import ObjectId

from app.db import get_db


def raise_flag(case_id: str, rule: str, detail: str, actor: str = "system:redflags",
               severity: str = "red") -> dict | None:
    """severity "red" = possible fraud, "yellow" = weaker proof that needs an admin call or visit.
    Both block closing until resolved with a note."""
    from app.core.cases import service as cases
    from app.core.ledger import service as ledger

    case = cases.get(case_id)
    if not case:
        return None
    db = get_db()
    existing = db.flags.find_one({"case_id": case["id"], "rule": rule, "detail": detail})
    if existing:
        return existing  # same warning twice is noise
    flag = {"case_id": case["id"], "case_code": case["code"], "rule": rule, "detail": detail[:500],
            "status": "open", "severity": severity, "raised_by": actor, "at": datetime.now(timezone.utc).isoformat()}
    flag["_id"] = db.flags.insert_one(flag).inserted_id
    ledger.append("flag.raised", col="flags", ref_id=flag["_id"], case_code=case["code"],
                  facts={"rule": rule, "case_id": case["id"]}, extra={"detail": flag["detail"], "severity": severity},
                  actor=actor)
    return flag


def open_flags(case_id: str) -> list[dict]:
    return list(get_db().flags.find({"case_id": case_id, "status": "open"}))


def flags_for(case_id: str) -> list[dict]:
    return list(get_db().flags.find({"case_id": case_id}).sort("at", 1))


def resolve_flag(flag_id: str, note: str, user: dict) -> dict:
    from app.core.ledger import service as ledger

    note = (note or "").strip()
    if len(note) < 10:
        raise ValueError("Write a resolution note of at least 10 characters.")
    db = get_db()
    flag = db.flags.find_one({"_id": ObjectId(flag_id)})
    if not flag or flag["status"] != "open":
        raise ValueError("Flag not found or already resolved.")
    db.flags.update_one({"_id": flag["_id"]}, {"$set": {
        "status": "resolved", "resolution_note": note, "resolved_by": user["id"],
        "resolved_at": datetime.now(timezone.utc).isoformat()}})
    ledger.append("flag.resolved", case_code=flag["case_code"],
                  extra={"rule": flag["rule"], "note": note}, actor=ledger.actor_of(user))
    return flag
