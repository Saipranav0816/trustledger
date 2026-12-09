"""General Fund: gifts made "where it is needed most", shared out to approved needs by an admin.

* A General Fund gift is a donation with kind="general", no need, and `allocated` (₹ shared so far).
* When an admin shares money to a need, the pool is drawn oldest gift first. Each piece becomes a
  normal paid donation on that need with kind="share" and `from_contribution` = the gift's ID.
  So the need's cap, "raised", spending checks, trail, tracker and alerts all work unchanged,
  and the original donor can follow every share.
* Ledger: every share is a `donation.paid` entry on the need (extra.from_fund) plus a
  `fund.allocated` entry that records the gift's new `allocated` total. verify() checks that
  the shares of each gift add up to its `allocated` and never exceed what was given.
* Rules: only admins share; an admin cannot share to a need they posted; never above a need's
  remaining cap or the pool balance. Money waiting longer than FUND_IDLE_DAYS shows red in Today.
"""
import secrets
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app import events
from app.config import get_settings
from app.core.cases import service as cases
from app.core.ledger import service as ledger
from app.db import get_db


class FundError(Exception):
    pass


def gifts(open_only: bool = False) -> list[dict]:
    q = {"kind": "general", "status": "paid"}
    rows = list(get_db().donations.find(q).sort("paid_at", 1))
    return [g for g in rows if g["amount"] - g.get("allocated", 0) > 0] if open_only else rows


def balance() -> int:
    return sum(g["amount"] - g.get("allocated", 0) for g in gifts(open_only=True))


def totals() -> dict:
    rows = gifts()
    given = sum(g["amount"] for g in rows)
    shared = sum(g.get("allocated", 0) for g in rows)
    return {"given": given, "shared": shared, "balance": given - shared, "gifts": len(rows),
            "idle": idle(), "oldest": oldest_waiting(), "idle_days": get_settings().fund_idle_days}


def oldest_waiting() -> str | None:
    w = gifts(open_only=True)
    return w[0]["paid_at"] if w else None


def idle() -> list[dict]:
    days = get_settings().fund_idle_days
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    return [g for g in gifts(open_only=True) if g["paid_at"] < cutoff]


def shares_of(contribution_id: str) -> list[dict]:
    return list(get_db().donations.find({"kind": "share", "from_contribution": contribution_id,
                                         "status": "paid"}).sort("paid_at", 1))


def suggestions() -> list[dict]:
    """Open needs with what is left, tagged so the admin can decide quickly."""
    open_ = [c for c in cases.list_cases({"state": {"$in": list(cases.OPEN_FOR_DONATIONS)}})
             if (c.get("cap") or 0) - c.get("raised", 0) > 0]
    for c in open_:
        c["left"] = (c.get("cap") or 0) - c.get("raised", 0)
        c["waiting_since"] = c.get("approved_at") or c.get("created_at", "")
        c["tags"] = []
    if open_:
        min(open_, key=lambda c: c["left"])["tags"].append("Closest to fully funded")
        min(open_, key=lambda c: c["waiting_since"])["tags"].append("Waiting longest")
        for c in open_:
            if c.get("raised", 0) == 0:
                c["tags"].append("No donations yet")
    open_.sort(key=lambda c: (not c["tags"], c["left"]))
    return open_


def allocate(case_code: str, amount: int, admin: dict) -> list[dict]:
    db = get_db()
    amount = int(amount)
    case = cases.get(case_code)
    if not case or case["state"] not in cases.OPEN_FOR_DONATIONS:
        raise FundError("This need is not open for money right now.")
    if case["created_by"] == admin["id"]:
        ledger.append("fund.self_allocation_blocked", case_code=case["code"], actor=ledger.actor_of(admin),
                      extra={"amount": amount})
        raise FundError("You posted this need, so another admin must share General Fund money to it.")
    if amount < 1:
        raise FundError("Enter an amount.")
    left = (case.get("cap") or 0) - case.get("raised", 0)
    if amount > left:
        raise FundError(f"{case['code']} only needs ₹{int(left or 0):,} more.")
    if amount > balance():
        raise FundError(f"The General Fund only has ₹{int(balance() or 0):,}.")
    # lock the money on the need first (atomic cap check, same as a direct gift)
    res = db.cases.update_one({"_id": ObjectId(case["id"]), "raised": case["raised"],
                               "state": {"$in": list(cases.OPEN_FOR_DONATIONS)}}, {"$inc": {"raised": amount}})
    if res.modified_count != 1:
        raise FundError("The need changed while you were sharing. Please try again.")
    made, todo = [], amount
    for g in gifts(open_only=True):
        if todo <= 0:
            break
        free = g["amount"] - g.get("allocated", 0)
        take = min(free, todo)
        r = db.donations.update_one({"_id": g["_id"], "allocated": g.get("allocated", 0)},
                                    {"$inc": {"allocated": take}})
        if r.modified_count != 1:
            continue  # another admin used this gift at the same moment; try the next one
        todo -= take
        now = cases.now()
        cid = "CN-" + secrets.token_hex(4).upper()
        share = {"contribution_id": cid, "kind": "share", "from_contribution": g["contribution_id"],
                 "donor_id": g["donor_id"], "donor_name": g["donor_name"], "donor_email": g.get("donor_email", ""),
                 "case_id": case["id"], "case_code": case["code"], "amount": take,
                 "razorpay_order_id": None, "razorpay_payment_id": None, "status": "paid",
                 "gateway": "general-fund", "created_at": now, "paid_at": now,
                 "allocated_by": admin["id"], "allocated_by_name": admin["name"]}
        ins = db.donations.insert_one(share)
        share["_id"] = ins.inserted_id
        new_alloc = g.get("allocated", 0) + take
        ledger.append("donation.paid", col="donations", ref_id=ins.inserted_id, case_code=case["code"],
                      facts={"amount": take, "contribution_id": cid, "case_id": case["id"],
                             "from_contribution": g["contribution_id"], "status": "paid"},
                      extra={"gateway": "General Fund", "from_fund": g["contribution_id"],
                             "note": f"Shared from the General Fund by {admin['name']}"},
                      actor=ledger.actor_of(admin))
        ledger.append("fund.allocated", col="donations", ref_id=g["_id"], case_code=case["code"],
                      facts={"allocated": new_alloc},
                      extra={"gift": g["contribution_id"], "share": cid, "amount": take},
                      actor=ledger.actor_of(admin))
        events.emit("donation.paid", {"case_id": case["id"], "code": case["code"], "contribution_id": cid,
                                      "amount": take, "donor_id": g["donor_id"], "from_fund": g["contribution_id"]})
        made.append(share)
    if todo > 0:  # pool raced away underneath us: give back the unused part of the lock
        db.cases.update_one({"_id": ObjectId(case["id"])}, {"$inc": {"raised": -todo}})
    if not made:
        raise FundError("Nothing was shared: the General Fund is empty.")
    fresh = cases.get(case["id"])
    if fresh["state"] == cases.APPROVED:
        cases._transition(fresh, cases.FUNDING, admin)
    return made


LEFTOVER_DONOR = "ngo-leftover"


def move_leftover(case: dict, user: dict) -> dict | None:
    """At close: money raised but not spent leaves the need and becomes a General Fund gift,
    so it can be locked to the next need. Recorded in `leftover_moves` (verify() subtracts it from
    the need's paid donations), on the ledger, and announced to the need's donors."""
    db = get_db()
    fresh = db.cases.find_one({"_id": ObjectId(case["id"])})
    left = int(fresh.get("raised", 0)) - int(fresh.get("spent", 0))
    if left <= 0:
        return None
    res = db.cases.update_one({"_id": fresh["_id"], "raised": fresh["raised"]}, {"$inc": {"raised": -left}})
    if res.modified_count != 1:
        return None
    now = cases.now()
    cid = "CN-" + secrets.token_hex(4).upper()
    gift = {"contribution_id": cid, "kind": "general", "source": "leftover", "from_case": fresh["code"],
            "donor_id": LEFTOVER_DONOR, "donor_name": f"Leftover from {fresh['code']}", "donor_email": "",
            "case_id": None, "case_code": None, "amount": left, "allocated": 0,
            "razorpay_order_id": None, "razorpay_payment_id": None, "status": "paid",
            "gateway": "leftover", "created_at": now, "paid_at": now}
    gid = db.donations.insert_one(gift).inserted_id
    mv = db.leftover_moves.insert_one({"case_id": str(fresh["_id"]), "case_code": fresh["code"], "amount": left,
                                       "gift": cid, "at": now, "by": user["id"] if user else "system"}).inserted_id
    ledger.append("fund.leftover_moved", col="donations", ref_id=gid, case_code=fresh["code"],
                  facts={"amount": left, "contribution_id": cid, "status": "paid", "from_case": fresh["code"]},
                  extra={"move_id": str(mv), "raised_after": fresh["raised"] - left, "spent": fresh["spent"],
                         "note": "Unspent money moved from the closed need to the General Fund"},
                  actor=ledger.actor_of(user))
    events.emit("fund.leftover_moved", {"case_id": str(fresh["_id"]), "code": fresh["code"], "amount": left,
                                        "contribution_id": cid})
    return gift


def leftover_of(case_code: str) -> int:
    return sum(m["amount"] for m in get_db().leftover_moves.find({"case_code": case_code}))


def check() -> list[str]:
    """Used by ledger.verify(): each gift's shares must add up to its `allocated`, within the gift."""
    out = []
    for g in gifts():
        s = sum(x["amount"] for x in shares_of(g["contribution_id"]))
        if s != g.get("allocated", 0) or s > g["amount"]:
            out.append(f"General Fund gift {g['contribution_id']}: shared {s} but recorded {g.get('allocated', 0)} of {g['amount']}.")
    return out
