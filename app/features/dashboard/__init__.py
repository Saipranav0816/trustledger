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
    donors = len(db.donations.distinct("donor_id", {"status": "paid", "source": {"$ne": "leftover"}}))
    return {
        "needs": len(live), "closed": len(closed), "raised": raised, "spent": spent,
        "verified_pct": round(100 * verified_spent / spent) if spent else 0,
        "unspent": raised - spent, "donors": donors,
        "donations": db.donations.count_documents({"status": "paid", "kind": {"$ne": "share"}, "source": {"$ne": "leftover"}}),
        **_fund(db),
        "open_flags": db.flags.count_documents({"status": "open"}),
        "ledger_entries": db.ledger.count_documents({}),
    }


def _fund(db) -> dict:
    """General Fund pool (read-only): given, shared out to needs, still waiting."""
    gifts = list(db.donations.find({"kind": "general", "status": "paid"}, {"amount": 1, "allocated": 1}))
    given = sum(g["amount"] for g in gifts)
    shared = sum(g.get("allocated", 0) for g in gifts)
    return {"fund_given": given, "fund_shared": shared, "fund_waiting": given - shared}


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
    if s["fund_given"]:
        tiles.insert(1, ("General Fund waiting", rupees(s["fund_waiting"])))
    html = "".join(f'<div class="stat"><div class="v">{v}</div><div class="k">{k}</div></div>' for k, v in tiles)
    return Markup(f'<div class="section-title"><h2>Live numbers</h2><a class="btn-plain" href="/dashboard">Dashboard and map →</a></div>'
                  f'<section class="grid" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">{html}</section>')



def bento_tile(request, **_):
    s = stats()
    flags = s["open_flags"]
    return Markup(f'<a class="tl-tile" href="/dashboard" data-reveal><span class="tl-tile-k">Spending verified</span>'
                  f'<span class="tl-tile-v">{s["verified_pct"]}%</span>'
                  f'<span class="tl-tile-s">{flags} open red flag{"" if flags == 1 else "s"} being checked</span></a>')

def register(app):
    from app.core.web import add_template_dir, register_nav, register_slot
    register_slot("home_bento", bento_tile)

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Dashboard", "/dashboard", ("public",))
    register_slot("home", home_slot)
