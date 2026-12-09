"""Fair-price check. A local snapshot of market prices (data/prices.json, works offline) gives a
predicted fair cost for food items while the coordinator fills the need form. If a need's
estimate, or a purchase bill, is about 20% or more above that fair cost, a yellow flag is
raised through raise_flag() so an admin looks before closing. This is a plain price lookup,
not AI. Own data: the snapshot file only."""
from pathlib import Path

from fastapi import APIRouter, Body, Depends
from markupsafe import Markup

from app.core.auth.security import require_role
from app.core.web import templates
from app.events import on
from app.flags import raise_flag

from . import prices

router = APIRouter()


@router.post("/fairprice/estimate")
def estimate(payload: dict = Body(...), user=Depends(require_role("coordinator", "admin"))):
    return prices.check(payload.get("items") or [])


@router.get("/fairprice/prices")
def table():
    return prices.snapshot()


def _on_case_created(data):
    from app.core.cases import service as cases
    case = cases.get(data["case_id"])
    r = prices.check([{"name": i["name"], "qty": i["qty"], "unit_cost": i["unit_cost"]} for i in case["items"]])
    if r["over_pct"] is not None and r["over_pct"] >= r["tolerance_pct"]:
        raise_flag(case["id"], "ABOVE_FAIR_PRICE",
                   f"Food items priced ₹{int(r['entered_matched'] or 0):,} vs fair ₹{int(r['fair_matched'] or 0):,} "
                   f"({r['over_pct']}% above market snapshot {r['as_of']})",
                   actor="system:fairprice", severity="yellow")


def _on_purchase(data):
    from app.db import get_db
    from bson import ObjectId
    pur = get_db().purchases.find_one({"_id": ObjectId(data["purchase_id"])})
    r = prices.check([{"name": i["name"], "qty": i["qty"], "unit_cost": 0} for i in pur["items"]])
    if not r["all_matched"] or not r["fair_matched"]:
        return  # bill has items without a market price; cannot compare the total fairly
    over = round(100 * (pur["amount"] - r["fair_matched"]) / r["fair_matched"])
    if over >= r["tolerance_pct"]:
        raise_flag(data["case_id"], "BILL_ABOVE_MARKET",
                   f"Invoice {pur['invoice_no']} ₹{int(pur['amount'] or 0):,} vs fair ₹{int(r['fair_matched'] or 0):,} "
                   f"({over}% above market snapshot {r['as_of']})",
                   actor="system:fairprice", severity="yellow")


def form_slot(request, **_):
    return Markup(templates.get_template("fairprice_box.html").render(snap=prices.snapshot()))


def register(app):
    from app.core.web import add_template_dir, register_slot

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_slot("need_form", form_slot)
    on("case.created")(_on_case_created)
    on("purchase.recorded")(_on_purchase)
