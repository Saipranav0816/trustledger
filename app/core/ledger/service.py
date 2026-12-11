"""Tamper-evident ledger (S1).

Every important action is appended as an entry chained to the one before it:

    hash = SHA256(prev_hash | seq | event | canonical_json(body) | actor | at)
    body = {"col", "ref_id", "case_code", "facts", "extra"}

* `facts`  = fields of the live record that must never change after this event
             (e.g. a donation's amount). verify() compares them with the live
             document, which is what catches a direct edit in MongoDB.
* `extra`  = context that is hashed but not compared (state, notes...).
* `sig`    = optional signature added by the signatures add-on; NOT part of the hash.

Genesis prev_hash is 64 zeros.
"""
import hashlib
import json
from datetime import datetime, timezone

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError

from app import events
from app.db import get_db

GENESIS = "0" * 64


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


def compute_hash(entry: dict) -> str:
    body = {k: entry.get(k) for k in ("col", "ref_id", "case_code", "facts", "extra")}
    raw = f"{entry['prev_hash']}|{entry['seq']}|{entry['event']}|{canonical(body)}|{entry['actor']}|{entry['at']}"
    return hashlib.sha256(raw.encode()).hexdigest()


def actor_of(user: dict | None) -> str:
    if not user:
        return "system"
    return f"{user['email']} ({user['role']})"


def append(event: str, *, col: str | None = None, ref_id=None, case_code: str | None = None,
           facts: dict | None = None, extra: dict | None = None, actor: str = "system") -> dict:
    db = get_db()
    for _ in range(5):  # retry if two writers race for the same seq
        last = db.ledger.find_one(sort=[("seq", DESCENDING)])
        entry = {
            "seq": (last["seq"] + 1) if last else 1,
            "event": event,
            "col": col,
            "ref_id": str(ref_id) if ref_id is not None else None,
            "case_code": case_code,
            "facts": facts or {},
            "extra": extra or {},
            "actor": actor,
            "at": datetime.now(timezone.utc).isoformat(),
            "prev_hash": last["hash"] if last else GENESIS,
        }
        entry["hash"] = compute_hash(entry)
        try:
            db.ledger.insert_one(entry)
            break
        except DuplicateKeyError:
            continue
    else:
        raise RuntimeError("Could not append to ledger")
    entry.pop("_id", None)
    events.emit("ledger.appended", entry)
    return entry


def _get_path(doc: dict, path: str):
    cur = doc
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _live_doc(col: str, ref_id: str):
    db = get_db()
    try:
        return db[col].find_one({"_id": ObjectId(ref_id)})
    except Exception:
        return db[col].find_one({"_id": ref_id})


def verify() -> dict:
    """Recompute the whole chain, then compare recorded facts with live records.

    Returns {ok, checked, broken_at, reason, problems:[...]}.
    """
    db = get_db()
    prev = GENESIS
    checked = 0
    problems: list[dict] = []
    latest: dict = {}
    live_cache: dict = {}
    for e in db.ledger.find().sort("seq", 1):
        checked += 1
        if e.get("seq") != checked:
            problems.append({"seq": e.get("seq"), "reason": f"Sequence discontinuity: expected #{checked}."})
        if e.get("prev_hash") != prev:
            problems.append({"seq": e["seq"], "reason": "Link broken: prev_hash does not match the entry before it."})
        if compute_hash(e) != e.get("hash"):
            problems.append({"seq": e["seq"], "reason": "Entry was edited: its hash no longer matches its contents."})
        prev = e.get("hash")
        if e.get("col") and e.get("ref_id") and e.get("facts"):
            for field, value in e["facts"].items():
                # a later entry may legitimately record a new value (e.g. re-approval);
                # the LATEST recorded value must match the live record
                latest[(e["col"], e["ref_id"], field)] = (e["seq"], value)
    for (col, ref_id, field), (seq, value) in latest.items():
        live = live_cache.get((col, ref_id))
        if (col, ref_id) not in live_cache:
            live = live_cache[(col, ref_id)] = _live_doc(col, ref_id)
        if live is None:
            missing = f"Record {col}/{ref_id} is missing from the database."
            if not any(p["reason"] == missing for p in problems):
                problems.append({"seq": seq, "reason": missing})
            continue
        got = _get_path(live, field)
        if canonical(got) != canonical(value):
            problems.append({"seq": seq, "reason":
                             f"Database was edited: {col}.{field} is {got!r} but the ledger recorded {value!r}."})
    # Running totals on cases must equal the sum of the ledgered records behind them.
    for case in db.cases.find():
        paid = sum(d["amount"] for d in db.donations.find({"case_id": str(case["_id"]), "status": "paid"}))
        paid -= sum(m["amount"] for m in db.leftover_moves.find({"case_id": str(case["_id"])}))  # moved to General Fund at close
        spent = sum(p["amount"] for p in db.purchases.find({"case_id": str(case["_id"])}))
        if case.get("raised", 0) != paid:
            problems.append({"seq": None, "reason": f"Case {case['code']}: raised is {case.get('raised')} but paid donations (incl. General Fund shares) add up to {paid}."})
        if case.get("spent", 0) != spent:
            problems.append({"seq": None, "reason": f"Case {case['code']}: spent is {case.get('spent')} but purchases add up to {spent}."})
    from app.core.fund import service as fund
    for reason in fund.check():
        problems.append({"seq": None, "reason": reason})
    # Stock balances must equal what came in minus the ledgered moves out.
    for b in db.batches.find():
        out = sum(m["qty"] for m in db.stock_moves.find({"batch_id": b["batch_id"], "direction": "out"}))
        if b.get("qty_out") != out or b.get("balance") != b.get("qty_in", 0) - out:
            problems.append({"seq": None, "reason": f"Batch {b['batch_id']}: balance {b.get('balance')} does not match {b.get('qty_in')} in minus {out} out."})
    problems.sort(key=lambda p: (p["seq"] is None, p["seq"] or 0))
    first = problems[0] if problems else None
    return {
        "ok": not problems,
        "checked": checked,
        "broken_at": first["seq"] if first else None,
        "reason": first["reason"] if first else None,
        "problems": problems,
        "head": prev,
    }


def entries_for_case(code: str) -> list[dict]:
    return list(get_db().ledger.find({"case_code": code}, {"_id": 0}).sort("seq", 1))


def recent(limit: int = 200, skip: int = 0) -> list[dict]:
    return list(get_db().ledger.find({}, {"_id": 0}).sort("seq", -1).skip(skip).limit(limit))
