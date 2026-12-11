"""Simple pages shared by all roles (home, role homes until later stages fill them)."""
from fastapi import APIRouter, Request

from app.core.web import render

router = APIRouter()


@router.get("/")
def home(request: Request):
    from app.core.cases import service as cases
    open_ = cases.list_cases({"state": {"$in": list(cases.OPEN_FOR_DONATIONS)}})
    open_.sort(key=lambda c: (c.get("cap") or 0) - c.get("raised", 0), reverse=True)
    done = cases.list_cases({"state": {"$in": [cases.CLOSED, cases.PROOF_SUBMITTED, cases.ALLOCATED]}})
    done.sort(key=lambda c: c.get("created_at", ""), reverse=True)
    return render(request, "home.html", {"featured": open_[:3], "recent": done[:max(0, 3 - len(open_[:3]))],
                                         "labels": cases.STATE_LABEL, "bento": _bento(done)})


def _bento(done: list) -> dict:
    """Core numbers for the home bento grid (add-ons add their own tiles via the home_bento slot)."""
    from app.core.ledger import service as ledger
    from app.db import get_db
    db = get_db()
    live = list(db.cases.find({"state": {"$nin": ["PENDING", "REJECTED"]}}, {"raised": 1, "spent": 1, "state": 1}))
    try:
        chain = ledger.verify()
    except Exception:
        chain = {"ok": False, "checked": 0}
    delivered = [c for c in done if c["state"] in ("PROOF_SUBMITTED", "CLOSED")]
    return {"raised": sum(c.get("raised", 0) for c in live), "spent": sum(c.get("spent", 0) for c in live),
            "needs": len(live), "closed": sum(1 for c in live if c["state"] == "CLOSED"),
            "donors": len(db.donations.distinct("donor_id", {"status": "paid", "source": {"$ne": "leftover"}})),
            "chain_ok": bool(chain.get("ok")), "entries": chain.get("checked", 0),
            "latest": delivered[0] if delivered else None}


from datetime import datetime as _dt, timezone as _tz
STARTED = _dt.now(_tz.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


@router.get("/health")
def health():
    import os
    from app.config import get_settings
    from app.db import get_db
    # Render sets RENDER_GIT_COMMIT / RENDER_GIT_BRANCH: lets the team check which code is live.
    # worker + started + needs: if these change between refreshes, the in-memory data was reset
    # (site slept/restarted) or more than one worker is running (each with its own copy).
    return {"ok": True, "commit": (os.getenv("RENDER_GIT_COMMIT") or "local")[:7],
            "branch": os.getenv("RENDER_GIT_BRANCH") or "local",
            "database": "in-memory (resets on restart)" if get_settings().mongo_url.startswith("mongomock") else "MongoDB",
            "worker": os.getpid(), "started": STARTED, "workers_setting": os.getenv("WEB_CONCURRENCY", "1"),
            "needs": get_db().cases.count_documents({})}

