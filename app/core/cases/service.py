"""Case (need) lifecycle. The state machine lives here and only here.

PENDING -approve-> APPROVED -first donation-> FUNDING -purchase-> ALLOCATED
   |                                         proof + OTP complete -> PROOF_SUBMITTED
   +-reject-> REJECTED                       admin verifies -> CLOSED (Verified & Closed)
                                             admin sends back -> ALLOCATED
"""
from datetime import datetime, timezone

from bson import ObjectId
from pymongo import ReturnDocument

from app import events
from app.core.cases.models import NeedIn
from app.core.ledger import service as ledger
from app.db import get_db

PENDING, APPROVED, FUNDING, ALLOCATED, PROOF_SUBMITTED, CLOSED, REJECTED = (
    "PENDING", "APPROVED", "FUNDING", "ALLOCATED", "PROOF_SUBMITTED", "CLOSED", "REJECTED")

STATE_LABEL = {
    PENDING: "Pending approval", APPROVED: "Approved · open for donations",
    FUNDING: "Funding", ALLOCATED: "Allocated", PROOF_SUBMITTED: "Proof submitted",
    CLOSED: "Verified & Closed", REJECTED: "Rejected",
}
OPEN_FOR_DONATIONS = (APPROVED, FUNDING)


class CaseError(Exception):
    """A rule of the workflow was broken; message is shown to the user."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _next_code() -> str:
    c = get_db().counters.find_one_and_update(
        {"_id": "case"}, {"$inc": {"n": 1}}, upsert=True, return_document=ReturnDocument.AFTER)
    return f"TL-{c['n']:04d}"


def get(case_id_or_code: str) -> dict | None:
    db = get_db()
    doc = db.cases.find_one({"code": case_id_or_code})
    if not doc:
        try:
            doc = db.cases.find_one({"_id": ObjectId(case_id_or_code)})
        except Exception:
            doc = None
    if doc:
        doc["id"] = str(doc["_id"])
    return doc


def list_cases(query: dict | None = None) -> list[dict]:
    out = []
    for d in get_db().cases.find(query or {}).sort("created_at", -1):
        d["id"] = str(d["_id"])
        out.append(d)
    return out


def create(need: NeedIn, user: dict, *, offline_meta: dict | None = None) -> dict:
    estimate = sum(i.qty * i.unit_cost for i in need.items)
    if estimate <= 0:
        raise CaseError("Estimated cost must be more than ₹0")
    doc = {
        "code": _next_code(),
        "title": need.title.strip(),
        "description": need.description.strip(),
        "beneficiary": need.beneficiary.model_dump(),
        "items": [i.model_dump() for i in need.items],
        "estimate": estimate,
        "cap": None,
        "raised": 0,
        "spent": 0,
        "lat": need.lat,
        "lng": need.lng,
        "state": PENDING,
        "created_by": user["id"],
        "created_by_name": user["name"],
        "created_at": now(),
        "history": [{"state": PENDING, "at": now(), "by": user["name"]}],
    }
    if offline_meta:
        doc["_id"] = offline_meta["_id"]
        for key in ("offline_uuid", "offline_digest", "intake_photo_sha256", "intake_photo_file"):
            doc[key] = offline_meta[key]
    res = get_db().cases.insert_one(doc)
    doc["id"] = str(res.inserted_id)
    ledger.append("case.created", col="cases", ref_id=doc["id"], case_code=doc["code"],
                  facts={"code": doc["code"], "estimate": estimate, "created_by": user["id"],
                         **({k: doc[k] for k in ("offline_uuid", "offline_digest", "intake_photo_sha256", "intake_photo_file")} if offline_meta else {})},
                  extra={"title": doc["title"], "village": doc["beneficiary"]["village"],
                         "items": len(doc["items"])},
                  actor=ledger.actor_of(user))
    events.emit("case.created", {"case_id": doc["id"], "code": doc["code"], "by": user["id"]})
    if not offline_meta:
        _maybe_auto_approve(doc, user)
    return doc


AUTO_ACTOR = "system:auto-approve"


def auto_approve_reasons(case: dict) -> list[str]:
    """Why this need can NOT be auto-approved (empty list = low risk, can be)."""
    from app.config import get_settings
    from app.db import get_db

    limit = get_settings().auto_approve_max
    db = get_db()
    why = []
    if limit <= 0:
        why.append("auto-approve is off")
    elif case["estimate"] >= limit:
        why.append(f"estimate ₹{int(case['estimate'] or 0):,} is not under ₹{int(limit or 0):,}")
    mine = [c["code"] for c in db.cases.find({"created_by": case["created_by"]}, {"code": 1})]
    if db.flags.count_documents({"case_code": {"$in": mine}, "status": "open"}):
        why.append("the coordinator has open flags")
    if db.cases.find_one({"code": {"$ne": case["code"]}, "state": {"$ne": REJECTED},
                          "beneficiary.phone": case["beneficiary"]["phone"]}):
        why.append("the beneficiary phone matches another need")
    return why


def _maybe_auto_approve(case: dict, user: dict) -> None:
    if auto_approve_reasons(case):
        return
    from datetime import timedelta
    until = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
    system = {"id": "system", "name": "System (auto-approve)"}
    _transition(case, APPROVED, system, {"cap": case["estimate"], "approved_by": "system",
                                         "approved_by_name": "System (auto-approve)", "approved_at": now(),
                                         "auto_approved": True, "undo_until": until})
    ledger.append("case.approved", col="cases", ref_id=case["id"], case_code=case["code"],
                  facts={"cap": case["estimate"], "approved_by": "system"},
                  extra={"estimate": case["estimate"], "auto": True,
                         "rule": "low risk: small need, coordinator has no open flags, no duplicate beneficiary",
                         "undo_until": until}, actor=AUTO_ACTOR)
    events.emit("case.approved", {"case_id": case["id"], "code": case["code"], "cap": case["estimate"], "by": "system"})


def undo_auto_approval(case_id: str, user: dict) -> dict:
    case = get(case_id)
    if not case or not case.get("auto_approved") or case["state"] != APPROVED:
        raise CaseError("Only an auto-approved need with no donations yet can be undone.")
    if case.get("raised", 0) > 0:
        raise CaseError("Donations already arrived; it can no longer be undone.")
    if case.get("undo_until", "") < now():
        raise CaseError("The 24-hour undo window has passed.")
    _transition(case, PENDING, user, {"cap": None, "approved_by": None, "auto_approved": False,
                                      "auto_undone_by": user["id"]})
    ledger.append("case.auto_approval_undone", col="cases", ref_id=case["id"], case_code=case["code"],
                  facts={"cap": None, "approved_by": None},
                  extra={"note": "returned to manual review"}, actor=ledger.actor_of(user))
    return case


def _transition(case: dict, to_state: str, user: dict, set_fields: dict | None = None) -> None:
    upd = {"state": to_state, **(set_fields or {})}
    get_db().cases.update_one(
        {"_id": ObjectId(case["id"]), "state": case["state"]},
        {"$set": upd, "$push": {"history": {"state": to_state, "at": now(), "by": user["name"] if user else "system"}}},
    )
    case.update(upd)


def approve(case_id: str, cap: int, user: dict) -> dict:
    case = get(case_id)
    if not case:
        raise CaseError("Case not found")
    if case["state"] != PENDING:
        raise CaseError(f"Only pending cases can be approved (this one is {STATE_LABEL[case['state']]})")
    if case["created_by"] == user["id"]:
        ledger.append("case.self_approval_blocked", case_code=case["code"],
                      extra={"reason": "creator tried to approve own case"}, actor=ledger.actor_of(user))
        raise CaseError("Separation of duties: you cannot approve a need you posted yourself.")
    cap = int(cap)
    if cap <= 0:
        raise CaseError("Funding cap must be more than ₹0")
    if cap > round(case["estimate"] * 1.1):
        raise CaseError(f"Cap cannot exceed the estimate by more than 10% (max {round(case['estimate'] * 1.1)})")
    _transition(case, APPROVED, user, {"cap": cap, "approved_by": user["id"],
                                       "approved_by_name": user["name"], "approved_at": now()})
    ledger.append("case.approved", col="cases", ref_id=case["id"], case_code=case["code"],
                  facts={"cap": cap, "approved_by": user["id"]},
                  extra={"estimate": case["estimate"]}, actor=ledger.actor_of(user))
    events.emit("case.approved", {"case_id": case["id"], "code": case["code"], "cap": cap, "by": user["id"]})
    return case


def reject(case_id: str, reason: str, user: dict) -> dict:
    case = get(case_id)
    if not case:
        raise CaseError("Case not found")
    if case["state"] != PENDING:
        raise CaseError("Only pending cases can be rejected")
    if case["created_by"] == user["id"]:
        raise CaseError("Separation of duties: you cannot review a need you posted yourself.")
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise CaseError("Please give a reason for rejecting")
    _transition(case, REJECTED, user, {"rejected_reason": reason, "rejected_by": user["id"]})
    ledger.append("case.rejected", col="cases", ref_id=case["id"], case_code=case["code"],
                  extra={"reason": reason}, actor=ledger.actor_of(user))
    events.emit("case.rejected", {"case_id": case["id"], "code": case["code"], "by": user["id"]})
    return case
