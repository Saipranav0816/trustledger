"""NGO Trust Score (I4): a public score out of 100 computed from the records themselves.
Why it exists: donors can compare NGOs at a glance, and every part tells the NGO exactly
what to do better (deliver on time, answer questions, clear warnings), so it pushes them to work harder.

  40 pts  spending proven on time: money on closed needs vs money on needs bought more than
          DELIVERY_DAYS ago that still have no verified proof (needs still inside the delivery
          window, or whose proof is waiting for an admin, are not counted against the NGO)
  20 pts  speed: median days from approval to close (≤ 14 days = full, 60+ days = 0)
  20 pts  open red flags (−5 each)
  20 pts  concerns unanswered for more than 7 days (−5 each)   [only if the concerns add-on is on]
Parts with no data yet (no closed needs) are left out and the rest scaled to 100; with no money
spent at all the score is "not enough data yet". If concerns is off, that part is left out too.
"""
import statistics
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Request
from markupsafe import Markup

from app.core.web import render
from app.db import get_db

router = APIRouter()
DELIVERY_DAYS = 14
HOW = {
    "Spending proven on time": "Deliver within 14 days of buying and upload the bill, photo and family's code.",
    "Speed from approval to close": "Buy and deliver quickly once a need is approved (14 days or less earns full points).",
    "Open red flags": "Look into every warning and fix or explain it (each open warning costs 5 points).",
    "Public concerns answered within 7 days": "Answer every public question within a week (each late answer costs 5 points).",
}


def score() -> dict:
    from app.features import is_on

    db = get_db()
    live = list(db.cases.find({"state": {"$nin": ["PENDING", "REJECTED"]}}))
    spent = sum(c.get("spent", 0) for c in live)
    proven = sum(c.get("spent", 0) for c in live if c["state"] == "CLOSED")
    if not spent:
        return {"score": None, "parts": [], "note": "Not enough data yet: the score starts once money is spent on needs."}
    from datetime import timedelta, timezone
    cutoff = (datetime.now(timezone.utc) - timedelta(days=DELIVERY_DAYS)).isoformat()
    overdue = 0
    for c in live:
        if c["state"] == "ALLOCATED":
            last_buy = db.purchases.find_one({"case_code": c["code"]}, sort=[("at", -1)])
            if last_buy and str(last_buy.get("at", "")) < cutoff:
                overdue += c.get("spent", 0)
    parts = []
    base = proven + overdue
    verified_pct = proven / base if base else 1.0
    parts.append({"name": "Spending proven on time", "max": 40, "got": round(40 * verified_pct),
                  "detail": (f"₹{int(proven):,} proven; ₹{int(overdue):,} overdue (bought over {DELIVERY_DAYS} days ago, no proof)"
                             if overdue else f"₹{int(proven):,} proven, nothing overdue")})
    days = []
    for c in live:
        if c["state"] == "CLOSED" and c.get("approved_at") and c.get("closed_at"):
            d = (datetime.fromisoformat(c["closed_at"]) - datetime.fromisoformat(c["approved_at"])).total_seconds() / 86400
            days.append(d)
    if days:
        med = statistics.median(days)
        got = 20 if med <= 14 else max(0, round(20 * (60 - med) / 46))
        parts.append({"name": "Speed from approval to close", "max": 20, "got": got, "detail": f"median {med:.1f} days"})
    # no closed needs yet: the speed part is left out (not counted as zero)
    flags = db.flags.count_documents({"status": "open"})
    parts.append({"name": "Open red flags", "max": 20, "got": max(0, 20 - 5 * flags), "detail": f"{flags} open"})
    if is_on("concerns"):
        from app.features.concerns import unanswered_count
        n = unanswered_count(older_than_days=7)
        parts.append({"name": "Public concerns answered within 7 days", "max": 20, "got": max(0, 20 - 5 * n),
                      "detail": f"{n} overdue"})
    for p_ in parts:
        p_["how"] = HOW.get(p_["name"], "")
    total_max = sum(p["max"] for p in parts)
    total = round(100 * sum(p["got"] for p in parts) / total_max) if total_max else 0
    return {"score": total, "parts": parts, "note": ""}


@router.get("/trust")
def page(request: Request):
    return render(request, "trust.html", {"t": score()})


@router.get("/api/trust")
def api():
    return score()


def home_slot(request, **_):
    s = score()["score"]
    val = (f'{s}<span class="muted" style="font-size:20px">/100</span>' if s is not None
           else '<span style="font-size:20px">not enough data yet</span>')
    return Markup(f'<a href="/trust" class="card card-link" style="display:flex;flex-wrap:wrap;align-items:center;gap:16px;margin-top:24px">'
                  f'<div><div class="eyebrow">NGO Trust Score</div><div class="money" style="font-size:48px;color:var(--ok-text)">{val}</div></div>'
                  f'<div class="small" style="flex:1;min-width:220px"><b>Choose an NGO you can trust.</b> '
                  f'<span class="muted">The score is worked out live from the records: on-time proof, speed, open warnings and answered questions. '
                  f'Nobody can type it in, and the NGO raises it only by working better.</span></div>'
                  f'<span class="btn-ghost">How it works →</span></a>')



def bento_tile(request, **_):
    s = score()["score"]
    if s is None:
        return Markup('<a class="tl-tile" href="/trust" data-reveal><span class="tl-tile-k">NGO Trust Score</span>'
                      '<span class="tl-tile-v tl-tile-v-sm">Coming soon</span><span class="tl-tile-s">There is not enough data yet: it needs a few closed needs.</span></a>')
    return Markup(f'<a class="tl-tile tl-tile-trust" href="/trust" data-reveal><span class="tl-tile-k">NGO Trust Score</span>'
                  f'<span class="tl-tile-v">{s}<small>/100</small></span><span class="tl-ring" style="--p:{s}" aria-hidden="true"></span>'
                  f'<span class="tl-tile-s">Worked out live from proof times, warnings and answered questions.</span></a>')

def register(app):
    from app.core.web import add_template_dir, register_nav, register_slot
    register_slot("home_bento", bento_tile)

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Trust score", "/trust", ("public",))
    register_slot("home", home_slot)
