"""Read-only, explainable General Fund allocation planner."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Request
from app.core.auth.security import require_role
from app.core.fund import service as fund
from app.core.web import render
from app.db import get_db
from pathlib import Path

router = APIRouter()

def plan(needs, balance, admin_id, flagged=(), now=None):
    now = now or datetime.now(timezone.utc)
    rows, held = [], []
    for c in needs:
        gap = max(0, int(c.get("cap") or 0) - int(c.get("raised") or 0))
        if not gap or c.get("state") not in ("APPROVED", "FUNDING"):
            continue
        if c.get("created_by") == admin_id or c["code"] in flagged:
            held.append({"code": c["code"], "reason": "Separation of duties" if c.get("created_by") == admin_id else "Open flag — review first"})
            continue
        try:
            stamp = datetime.fromisoformat(c.get("approved_at") or c["created_at"])
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            days = max(0, (now-stamp).days)
        except (ValueError, KeyError, TypeError):
            days = 0
        # No verified urgency field exists: do not infer urgency from personal details.
        wait = min(days / 30, 1) * 45
        deprivation = gap / max(1, int(c["cap"])) * 35
        completion = (1-gap / max(1, int(c["cap"]))) * 20
        rows.append({"code": c["code"], "title": c["title"], "gap": gap, "days": days,
                     "wait": round(wait, 1), "deprivation": round(deprivation, 1),
                     "completion": round(completion, 1), "score": round(wait+deprivation+completion, 2)})
    rows.sort(key=lambda r: (-r["score"], -r["days"], r["gap"], r["code"]))
    remaining = max(0, int(balance))
    for r in rows:
        r["recommended"] = min(remaining, r["gap"])
        remaining -= r["recommended"]
    return {"rows": rows, "held": held, "balance": max(0, int(balance)), "remaining": remaining}

@router.get("/admin/smartfund")
def page(request: Request, user=Depends(require_role("admin"))):
    flagged = {f["case_code"] for f in get_db().flags.find({"status":"open"}) if f.get("case_code")}
    return render(request, "smartfund.html", {"p": plan(fund.suggestions(), fund.balance(), user["id"], flagged)})

def register(app):
    from app.core.web import add_template_dir, register_nav
    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Smart allocation", "/admin/smartfund", ("admin",))
