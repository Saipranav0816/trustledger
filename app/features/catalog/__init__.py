"""Addable village items: one shared item list (catalogue) with a unit and a reference price.
A field coordinator can propose a new item (for example "Mosquito net"); it appears in the
admin's Today inbox; once another person approves it, everyone can pick it on the need form and
its price fills in by itself. Own collection: catalog_items. Approvals are written to the ledger."""
import re
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId
from fastapi import APIRouter, Depends, Form, Request
from markupsafe import Markup, escape

from app.core.auth.security import require_role
from app.core.ledger import service as ledger
from app.core.web import go, render, templates
from app.db import get_db

router = APIRouter()

# Starting list: (name, unit, reference ₹ per unit, words people use). Reference prices are
# approximate retail prices for Karnataka (Dec 2026) that the NGO can edit; see docs/04.
STARTER = [
    ("Rice (kg)", "kg", 50, ["rice", "akki", "chawal"]),
    ("Wheat flour / atta (kg)", "kg", 45, ["atta", "flour"]),
    ("Toor dal (kg)", "kg", 150, ["dal", "toor dal", "bele"]),
    ("Cooking oil (litre)", "litre", 150, ["oil", "enne"]),
    ("Sugar (kg)", "kg", 45, ["sugar", "sakkare"]),
    ("Salt (kg)", "kg", 25, ["salt", "uppu"]),
    ("Ragi (kg)", "kg", 50, ["ragi"]),
    ("Milk powder (kg)", "kg", 450, ["milk powder"]),
    ("Notebook", "piece", 50, ["notebook", "copy"]),
    ("School bag", "piece", 500, ["bag", "school bag"]),
    ("School uniform", "set", 600, ["uniform"]),
    ("Blanket", "piece", 350, ["blanket", "kambali"]),
    ("Medicine kit", "kit", 500, ["medicine"]),
    ("Sanitary pads (pack)", "pack", 60, ["pads"]),
    ("Soap", "piece", 40, ["soap"]),
    ("Slippers (pair)", "pair", 150, ["slippers", "chappal"]),
]


def now():
    return datetime.now(timezone.utc).isoformat()


def seed() -> None:
    db = get_db()
    if db.catalog_items.count_documents({}):
        return
    t = now()
    db.catalog_items.insert_many([
        {"name": n, "unit": u, "ref_price": p, "aliases": a, "status": "approved", "proposed_by": "system",
         "proposed_by_name": "Starter list", "note": "", "at": t, "approved_by": "system", "approved_at": t}
        for n, u, p, a in STARTER])


def approved() -> list[dict]:
    return list(get_db().catalog_items.find({"status": "approved"}).sort("name", 1))


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9ऀ-ॿಀ-೿]", "", name.lower())


@router.get("/catalog")
def page(request: Request, user=Depends(require_role("coordinator", "admin"))):
    db = get_db()
    return render(request, "catalog.html", {
        "items": approved(), "pending": list(db.catalog_items.find({"status": "pending"}).sort("at", 1)),
        "rejected": list(db.catalog_items.find({"status": "rejected"}).sort("at", -1).limit(10)),
        "msg": request.query_params.get("msg"), "error": request.query_params.get("err")})


@router.post("/catalog/propose")
def propose(name: str = Form(...), unit: str = Form(...), ref_price: int = Form(...), aliases: str = Form(""),
            note: str = Form(""), user=Depends(require_role("coordinator", "admin"))):
    name, unit = name.strip()[:80], unit.strip()[:20]
    if len(name) < 2 or not unit or not 1 <= ref_price <= 1_000_000:
        return go("/catalog", err="Give a name, a unit and a price between ₹1 and ₹10,00,000.")
    db = get_db()
    k = _key(name)
    if any(_key(i["name"]) == k for i in db.catalog_items.find({"status": {"$in": ["approved", "pending"]}})):
        return go("/catalog", err=f"“{name}” is already on the list or waiting for approval.")
    doc = {"name": name, "unit": unit, "ref_price": ref_price,
           "aliases": [a.strip().lower() for a in aliases.split(",") if a.strip()][:10],
           "note": note.strip()[:300], "status": "pending", "proposed_by": user["id"],
           "proposed_by_name": user["name"], "at": now()}
    doc["_id"] = db.catalog_items.insert_one(doc).inserted_id
    ledger.append("catalog.proposed", extra={"item": name, "unit": unit, "ref_price": ref_price},
                  actor=ledger.actor_of(user))
    return go("/catalog", msg=f"“{name}” sent to an admin for a one-time approval.")


@router.post("/catalog/{item_id}/decide")
def decide(item_id: str, action: str = Form(...), reason: str = Form(""), user=Depends(require_role("admin"))):
    db = get_db()
    item = db.catalog_items.find_one({"_id": ObjectId(item_id), "status": "pending"}) if ObjectId.is_valid(item_id) else None
    back = "/admin"
    if not item:
        return go(back, err="That item is not waiting for approval.")
    if item["proposed_by"] == user["id"]:
        return go(back, err="Another admin must approve an item you proposed.")
    if action == "approve":
        db.catalog_items.update_one({"_id": item["_id"]}, {"$set": {"status": "approved", "approved_by": user["id"],
                                                                     "approved_at": now()}})
        ledger.append("catalog.approved", extra={"item": item["name"], "unit": item["unit"],
                                                 "ref_price": item["ref_price"]}, actor=ledger.actor_of(user))
        return go(back, msg=f"“{item['name']}” is now on the shared item list.")
    db.catalog_items.update_one({"_id": item["_id"]}, {"$set": {"status": "rejected", "reason": reason.strip()[:200],
                                                                 "approved_by": user["id"], "approved_at": now()}})
    return go(back, msg=f"“{item['name']}” was not added.")


def inbox_tasks(user):
    out = []
    for i in get_db().catalog_items.find({"status": "pending"}):
        body = Markup(f"<b>{escape(i['name'])}</b> · ₹{int(i['ref_price'] or 0):,} per {escape(i['unit'])}"
                      f"<div class='text-xs'>Proposed by {escape(i['proposed_by_name'])}"
                      f"{' · ' + str(escape(i['note'])) if i.get('note') else ''}</div>")
        if i["proposed_by"] == user["id"]:
            actions = Markup("<span class='text-xs'>You proposed this; another admin approves.</span>")
        else:
            actions = Markup(
                f"<form method='post' action='/catalog/{i['_id']}/decide' class='flex gap-1'>"
                f"<button class='btn' name='action' value='approve'>Add to item list</button>"
                f"<button class='btn-ghost' name='action' value='reject'>Not needed</button></form>")
        out.append({"title": "New village item to approve", "level": "amber", "since": i["at"],
                    "body": body, "actions": actions})
    return out


def form_slot(request, **_):
    return Markup(templates.get_template("catalog_form.html").render(items=approved()))


def register(app):
    from app.core.web import add_template_dir, register_inbox, register_nav, register_slot

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Items", "/catalog", ("coordinator", "admin"))
    register_slot("need_form", form_slot)
    register_inbox(inbox_tasks)
    try:
        seed()
    except Exception:
        pass
