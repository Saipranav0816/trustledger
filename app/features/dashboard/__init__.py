"""Public transparency dashboard (S5): totals, % verified, open flags, map of needs (Leaflet + OSM, free)."""
from pathlib import Path

from fastapi import APIRouter, Request
from markupsafe import Markup

from app.core.web import render, rupees
from app.db import get_db

router = APIRouter()


def stats() -> dict:
    db = get_db()
    live = list(db.cases.find({"state": {"$nin": ["PENDING", "REJECTED"]}}))
    raised = sum(c.get("raised", 0) for c in live)
    spent = sum(c.get("spent", 0) for c in live)
    closed = [c for c in live if c["state"] == "CLOSED"]
    verified_spent = sum(c.get("spent", 0) for c in closed)
    donors = len(db.donations.distinct("donor_id", {"status": "paid"}))
    return {
        "needs": len(live), "closed": len(closed), "raised": raised, "spent": spent,
        "verified_pct": round(100 * verified_spent / spent) if spent else 0,
        "unspent": raised - spent, "donors": donors,
        "donations": db.donations.count_documents({"status": "paid"}),
        "open_flags": db.flags.count_documents({"status": "open"}),
        "ledger_entries": db.ledger.count_documents({}),
    }


@router.get("/dashboard")
def dashboard(request: Request):
    from app.core.ledger import service as ledger
    return render(request, "dashboard.html", {"s": stats(), "verify": ledger.verify()})


@router.get("/api/stats")
def api_stats():
    return stats()


def home_slot(request, **_):
    s = stats()
    tiles = [("Raised", rupees(s["raised"])), ("Spent", rupees(s["spent"])),
             ("Spending verified", f"{s['verified_pct']}%"), ("Needs closed", f"{s['closed']} / {s['needs']}"),
             ("Open red flags", str(s["open_flags"]))]
    html = "".join(f'<div class="border border-black p-3"><div class="label">{k}</div><div class="text-2xl font-black">{v}</div></div>'
                   for k, v in tiles)
    return Markup(f'<section class="grid grid-cols-2 md:grid-cols-5 gap-2 mt-6">{html}</section>'
                  f'<a class="underline text-sm" href="/dashboard">Open the public dashboard and map →</a>')


def register(app):
    from app.core.web import add_template_dir, register_nav, register_slot

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Dashboard", "/dashboard", ("public",))
    register_slot("home", home_slot)
