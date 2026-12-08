"""Tamper demo for judges (DEMO_TOOLS=true). These buttons change the database DIRECTLY,
the way a dishonest insider with database access would, bypassing the app and the ledger.
Then "Verify ledger" shows exactly where the record was changed. "Undo" puts it back.
Turn DEMO_TOOLS off for any real deployment."""
from fastapi import APIRouter, Depends, HTTPException, Request

from app.config import get_settings
from app.core.auth.security import require_role
from app.core.web import go, render
from app.db import get_db

router = APIRouter()


def _guard():
    if not get_settings().demo_tools:
        raise HTTPException(404, "Not found")


@router.get("/admin/demo-tools")
def page(request: Request, user=Depends(require_role("admin")), msg: str = "", err: str = ""):
    _guard()
    db = get_db()
    return render(request, "demo_tools.html", {
        "don": db.donations.find_one({"status": "paid"}, sort=[("paid_at", 1)]),
        "active": list(db.demo_tamper.find()), "flash": msg or err or None, "flash_bad": bool(err)})


@router.post("/admin/demo-tools/{kind}")
def tamper(kind: str, user=Depends(require_role("admin"))):
    _guard()
    db = get_db()
    if kind == "undo":
        for t in db.demo_tamper.find():
            db[t["col"]].update_one({"_id": t["doc_id"]}, {"$set": {t["field"]: t["original"]}})
        db.demo_tamper.delete_many({})
        return go("/admin/demo-tools", msg="All demo changes undone. Press Verify again: it is green.")
    if db.demo_tamper.count_documents({}):
        return go("/admin/demo-tools", err="Undo the current change first.")
    if kind == "donation":
        d = db.donations.find_one({"status": "paid"}, sort=[("paid_at", 1)])
        if not d:
            return go("/admin/demo-tools", err="No paid donation yet.")
        db.demo_tamper.insert_one({"col": "donations", "doc_id": d["_id"], "field": "amount", "original": d["amount"]})
        db.donations.update_one({"_id": d["_id"]}, {"$set": {"amount": d["amount"] * 10}})
        return go("/ledger?verify=1")
    if kind == "ledger":
        e = db.ledger.find_one({"event": "case.approved"}, sort=[("seq", 1)])
        if not e:
            return go("/admin/demo-tools", err="No approval on the ledger yet.")
        db.demo_tamper.insert_one({"col": "ledger", "doc_id": e["_id"], "field": "extra", "original": e["extra"]})
        db.ledger.update_one({"_id": e["_id"]}, {"$set": {"extra": {**e["extra"], "estimate": 1}}})
        return go("/ledger?verify=1")
    raise HTTPException(404, "Unknown demo action")
