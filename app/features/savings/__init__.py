"""Savings: when the NGO buys for less than planned, show it to everyone.

Read-only add-on. For each need with a recorded purchase it works out:
  * saved vs plan   = the approved estimate - what the bills actually cost
  * saved vs market = fair market price of the billed items - the bills (needs the fairprice add-on
                      and every billed item on its price list; otherwise left out)
Shown on the need page, the donor's trail and receipt, and as a "Saved by smart buying" total on home.
Nothing is written to core data.
"""
from markupsafe import Markup, escape

from app.core.cases import service as cases
from app.core.web import rupees
from app.db import get_db

BOUGHT = {"ALLOCATED", "PROOF_SUBMITTED", "CLOSED"}


def for_case(case: dict) -> dict | None:
    if not case or case.get("state") not in BOUGHT:
        return None
    purchases = list(get_db().purchases.find({"case_code": case["code"]}))
    if not purchases:
        return None
    spent = sum(p["amount"] for p in purchases)
    est = int(case.get("estimate") or 0)
    out = {"spent": spent, "estimate": est, "vs_plan": max(est - spent, 0), "vs_market": None, "fair": None,
           "unspent": max(int(case.get("raised", 0)) - int(case.get("spent", 0)), 0),
           "moved": sum(m["amount"] for m in get_db().leftover_moves.find({"case_code": case["code"]})),
           "moved_gift": (get_db().leftover_moves.find_one({"case_code": case["code"]}) or {}).get("gift")}
    try:
        from app.features import is_on
        if is_on("fairprice"):
            from app.features.fairprice import prices
            fair = 0
            for p in purchases:
                r = prices.check([{"name": i["name"], "qty": i["qty"], "unit_cost": 0} for i in p.get("items", [])])
                if not r["all_matched"] or not r["fair_matched"]:
                    fair = None
                    break
                fair += r["fair_matched"]
            if fair:
                out["fair"], out["vs_market"] = fair, max(fair - spent, 0)
    except Exception:
        pass
    return out


def total() -> dict:
    saved, n = 0, 0
    for c in get_db().cases.find({"state": {"$in": list(BOUGHT)}}):
        c["id"] = str(c["_id"])
        s = for_case(c)
        if s and s["vs_plan"] > 0:
            saved += s["vs_plan"]
            n += 1
    return {"saved": saved, "needs": n}


def _box(s: dict, case: dict) -> Markup:
    if not s or (s["vs_plan"] <= 0 and not s["vs_market"]):
        return Markup("")
    lines = []
    if s["vs_plan"] > 0:
        pct = round(100 * s["vs_plan"] / s["estimate"]) if s["estimate"] else 0
        lines.append(f'<div class="saved-big">{rupees(s["vs_plan"])} <small>saved ({pct}% under plan)</small></div>'
                     f'<div class="small muted">Planned {rupees(s["estimate"])} · bills came to {rupees(s["spent"])}</div>'
                     f'<div class="ex-meter" aria-label="Recorded cost as share of plan"><span style="width:{min(100,max(0,100-pct))}%"></span></div>'
                     '<div class="small muted">Recorded spending relative to estimate, not a forecast of final savings.</div>')
    if s["vs_market"]:
        lines.append(f'<div class="small" style="margin-top:6px">{rupees(s["vs_market"])} below the fair market price '
                     f'({rupees(s["fair"])}) for these items</div>')
    if s["moved"] > 0:
        lines.append(f'<div class="small" style="margin-top:6px">The leftover {rupees(s["moved"])} moved to the '
                     f'<a href="/receipt/{escape(s["moved_gift"] or "")}">General Fund</a> when this need closed, '
                     f'so it can help the next family.</div>')
    if s["unspent"] > 0:
        lines.append(f'<div class="small muted" style="margin-top:6px">{rupees(s["unspent"])} of donated money is not spent yet. '
                     f'It stays locked to this need until it closes, then any leftover moves to the General Fund.</div>')
    return Markup('<div class="card saved-card"><div class="eyebrow">Money saved by smart buying</div>'
                  + "".join(lines) + "</div>")


def case_slot(request, case=None, **_):
    return _box(for_case(case), case) if case else ""


def trail_slot(request, don=None, case=None, **_):
    return _box(for_case(case), case) if case else ""


def receipt_slot(request, don=None, **_):
    if not don or not don.get("case_id"):
        return ""
    case = cases.get(don["case_id"])
    return _box(for_case(case), case)


def home_slot(request, **_):
    t = total()
    if t["saved"] <= 0:
        return ""
    return Markup(f'<div class="card saved-card" style="display:flex;gap:16px;align-items:center;flex-wrap:wrap">'
                  f'<img src="/static/art/brand.svg" width="46" height="46" alt=""><div><div class="eyebrow">Saved by smart buying</div>'
                  f'<div class="saved-big">{escape(rupees(t["saved"]))}</div>'
                  f'<div class="small muted">Bills came in under plan on {t["needs"]} need{"" if t["needs"] == 1 else "s"}. Every bill is on the public ledger.</div></div></div>')



def bento_tile(request, **_):
    t = total()
    if t["saved"] <= 0:
        return ""
    return Markup(f'<a class="tl-tile" href="/ledger" data-reveal><span class="tl-tile-k">Saved by smart buying</span>'
                  f'<span class="tl-tile-v">{escape(rupees(t["saved"]))}</span>'
                  f'<span class="tl-tile-s">Bills came in under plan on {t["needs"]} need{"" if t["needs"] == 1 else "s"}.</span></a>')

def register(app):
    from app.core.web import register_slot
    register_slot("home_bento", bento_tile)
    register_slot("case_side", case_slot)
    register_slot("trail", trail_slot)
    register_slot("receipt", receipt_slot)
    register_slot("home", home_slot)
