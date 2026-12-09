"""The admin's single "Today" inbox: every task that needs an admin, with the next action,
automatic checks shown as a traffic light, flagged items first, then oldest first."""
from app.core.cases import service as cases
from app.core.proofs import service as proofs
from app.db import get_db

RANK = {"red": 0, "yellow": 1, "amber": 1, "green": 2}


def _since(case) -> str:
    h = case.get("history") or []
    return h[-1]["at"] if h else case.get("created_at", "")


def _worst(checks) -> str:
    return min((c["level"] for c in checks), key=lambda lv: RANK[lv], default="green")


def approval_checks(case, user) -> list[dict]:
    db = get_db()
    out = []
    own = case["created_by"] == user["id"]
    out.append({"name": "Posted by", "level": "red" if own else "green",
                "detail": "you (another admin must approve)" if own else case.get("created_by_name", "")})
    dup = db.cases.find_one({"code": {"$ne": case["code"]}, "state": {"$ne": cases.REJECTED},
                             "beneficiary.phone": case["beneficiary"]["phone"]})
    out.append({"name": "Beneficiary", "level": "amber" if dup else "green",
                "detail": f"same phone as {dup['code']}" if dup else "no duplicate phone"})
    n = db.flags.count_documents({"case_code": case["code"], "status": "open"})
    out.append({"name": "Open flags", "level": "red" if n else "green", "detail": f"{n} open" if n else "none"})
    return out


def _fund_tasks() -> list[dict]:
    from markupsafe import Markup
    from app.config import get_settings
    from app.core.fund import service as fund
    from app.core.web import rupees
    bal = fund.balance()
    if bal <= 0:
        return []
    idle = fund.idle()
    days = get_settings().fund_idle_days
    level = "red" if idle else "amber"
    body = (f"<b>{rupees(bal)}</b> from donors who said “wherever it is needed most” is waiting to be locked to needs."
            + (f" <b>{len(idle)} gift{'' if len(idle) == 1 else 's'} {'has' if len(idle) == 1 else 'have'} waited more than {days} days.</b>" if idle else ""))
    return [{"kind": "addon", "title": "Share the General Fund" + (" · waiting too long" if idle else ""),
             "level": level, "since": fund.oldest_waiting() or cases.now(), "body": Markup(body),
             "actions": Markup('<a class="btn btn-sm" href="/admin/fund">Share it out</a>')}]


def build(user: dict) -> dict:
    db = get_db()
    tasks = []
    for c in cases.list_cases({"state": cases.PENDING}):
        ch = approval_checks(c, user)
        tasks.append({"kind": "approve", "case": c, "checks": ch, "level": _worst(ch), "since": c["created_at"],
                      "title": "Approve need"})
    for c in cases.list_cases({"state": cases.APPROVED, "auto_approved": True}):
        if c.get("raised", 0) == 0 and c.get("undo_until", "") > cases.now():
            tasks.append({"kind": "auto", "case": c, "checks": [], "level": "green", "since": c["approved_at"],
                          "title": "Auto-approved (undo possible for 24 h)"})
    for c in cases.list_cases({"state": cases.FUNDING}):
        full = c["raised"] >= (c["cap"] or 0)
        tasks.append({"kind": "buy", "case": c, "checks": [], "level": "green", "since": _since(c),
                      "title": "Buy items" + (" · fully funded" if full else f" · ₹{int(c['raised'] or 0):,} of ₹{int(c['cap'] or 0):,} raised")})
    for c in cases.list_cases({"state": cases.PROOF_SUBMITTED}):
        ch = proofs.checks(c, user)
        tasks.append({"kind": "review", "case": c, "checks": ch, "level": _worst(ch), "since": _since(c),
                      "title": "Check proof and close"})
    flagged_codes = {t["case"]["code"] for t in tasks}
    for f in db.flags.find({"status": "open"}):
        if f["case_code"] in flagged_codes:
            continue  # shown inside that case's task already
        c = cases.get(f["case_code"])
        if c:
            tasks.append({"kind": "flag", "case": c, "flag": f, "checks": [], "since": f["at"],
                          "level": "yellow" if f.get("severity") == "yellow" else "red", "title": "Warning: " + __import__("app.core.web", fromlist=["flag_label"]).flag_label(f["rule"])})
    for c in cases.list_cases({"state": cases.CLOSED, "spot_check.status": "due"}):
        tasks.append({"kind": "spot", "case": c, "checks": [], "level": "amber", "since": c["spot_check"]["picked_at"],
                      "title": "Random spot check: call or visit"})
    tasks.extend(_fund_tasks())
    from app.core.web import inbox_extra
    tasks.extend(inbox_extra(user))  # add-on tasks, e.g. new catalogue items to approve
    tasks.sort(key=lambda t: (RANK.get(t["level"], 1), t["since"]))
    clean_close = [t for t in tasks if t["kind"] == "review" and t["level"] == "green"]
    return {"tasks": tasks, "clean_close": len(clean_close),
            "counts": {k: sum(1 for t in tasks if t["kind"] == k) for k in
                       ("approve", "auto", "buy", "review", "flag", "spot", "addon")}}
