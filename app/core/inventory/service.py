"""Step 4a · Buy. Purchases (vendor invoice) and stock batches.

Rules enforced here:
* money spent on a case can never exceed the money raised for it;
* a batch's balance can never go below zero;
* the first purchase moves the case FUNDING -> ALLOCATED.
"""
import secrets
from datetime import datetime, timezone

from bson import ObjectId

from app import events
from app.core.cases import service as cases
from app.core.files import save_upload
from app.core.ledger import service as ledger
from app.db import get_db

BUYABLE = (cases.FUNDING, cases.ALLOCATED)


class InventoryError(Exception):
    pass


def _batch_id() -> str:
    return "B-" + datetime.now(timezone.utc).strftime("%y%m%d") + "-" + secrets.token_hex(2).upper()


def record_purchase(case_code: str, vendor: str, invoice_no: str, amount: int, items: list[dict],
                    invoice: tuple[bytes, str], user: dict, dispatch: bool = True) -> dict:
    db = get_db()
    case = cases.get(case_code)
    if not case:
        raise InventoryError("Case not found")
    if case["state"] not in BUYABLE:
        raise InventoryError(f"Purchases can be recorded only after donations arrive (case is {cases.STATE_LABEL[case['state']]}).")
    vendor, invoice_no, amount = vendor.strip(), invoice_no.strip().upper(), int(amount)
    if not vendor or not invoice_no:
        raise InventoryError("Vendor and invoice number are required.")
    if amount <= 0:
        raise InventoryError("Invoice amount must be more than ₹0.")
    if case["spent"] + amount > case["raised"]:
        raise InventoryError(f"Overspend blocked: only ₹{int(case['raised'] - case['spent'] or 0):,} of donated money is unspent on {case['code']}.")
    items = [i for i in items if i.get("name") and int(i.get("qty") or 0) > 0]
    if not items:
        raise InventoryError("Add at least one item with a quantity.")
    f = save_upload(*invoice)

    # atomic: spend only if the unspent balance is still enough
    res = db.cases.update_one({"_id": ObjectId(case["id"]), "spent": case["spent"]}, {"$inc": {"spent": amount}})
    if res.modified_count != 1:
        raise InventoryError("Case changed while saving; please try again.")
    pur = {
        "case_id": case["id"], "case_code": case["code"], "vendor": vendor, "invoice_no": invoice_no,
        "amount": amount, "items": [{"name": i["name"].strip(), "qty": int(i["qty"])} for i in items],
        "invoice_file": f["file"], "invoice_public": f["public_file"], "invoice_sha256": f["sha256"],
        "invoice_name": f["original_name"],
        "by": user["id"], "by_name": user["name"], "at": cases.now(),
    }
    pur_id = db.purchases.insert_one(pur).inserted_id
    pur["id"] = str(pur_id)
    if case["state"] == cases.FUNDING:
        cases._transition(case, cases.ALLOCATED, user)
    ledger.append("purchase.recorded", col="purchases", ref_id=pur_id, case_code=case["code"],
                  facts={"amount": amount, "invoice_no": invoice_no, "invoice_sha256": f["sha256"],
                         "vendor": vendor, "case_id": case["id"]},
                  extra={"items": pur["items"]}, actor=ledger.actor_of(user))
    events.emit("purchase.recorded", {"case_id": case["id"], "code": case["code"], "purchase_id": pur["id"],
                                      "amount": amount, "invoice_no": invoice_no, "vendor": vendor,
                                      "estimate": case["estimate"], "by": user["id"]})
    events.emit("proof.invoice_uploaded", {"case_id": case["id"], "code": case["code"],
                                           "purchase_id": pur["id"], "sha256": f["sha256"]})

    for it in pur["items"]:
        batch = {"batch_id": _batch_id(), "item": it["name"], "qty_in": it["qty"], "qty_out": 0,
                 "balance": it["qty"], "purchase_id": pur["id"], "case_code": case["code"], "at": cases.now()}
        b_id = db.batches.insert_one(batch).inserted_id
        _move(batch["batch_id"], case, "in", it["qty"], user, ref_col="batches", ref_id=b_id,
              facts={"batch_id": batch["batch_id"], "item": it["name"], "qty_in": it["qty"]})
        if dispatch:
            stock_out(batch["batch_id"], it["qty"], user)
    return pur


def _move(batch_id, case, direction, qty, user, ref_col=None, ref_id=None, facts=None):
    db = get_db()
    mv = {"batch_id": batch_id, "case_code": case["code"], "direction": direction, "qty": qty,
          "by": user["id"], "at": cases.now()}
    mv_id = db.stock_moves.insert_one(mv).inserted_id
    ledger.append("stock.moved", col=ref_col or "stock_moves", ref_id=ref_id or mv_id, case_code=case["code"],
                  facts=facts or {"batch_id": batch_id, "direction": direction, "qty": qty},
                  extra={"direction": direction}, actor=ledger.actor_of(user))
    events.emit("stock.moved", {"case_id": case["id"], "code": case["code"], "batch_id": batch_id,
                                "direction": direction, "qty": qty})


def stock_out(batch_id: str, qty: int, user: dict) -> dict:
    db = get_db()
    qty = int(qty)
    if qty <= 0:
        raise InventoryError("Quantity must be more than 0.")
    b = db.batches.find_one({"batch_id": batch_id})
    if not b:
        raise InventoryError("Batch not found.")
    if qty > b["balance"]:
        raise InventoryError(f"Negative stock blocked: batch {batch_id} has only {b['balance']} left.")
    res = db.batches.update_one({"_id": b["_id"], "balance": b["balance"]},
                                {"$inc": {"balance": -qty, "qty_out": qty}})
    if res.modified_count != 1:
        raise InventoryError("Stock changed while saving; please try again.")
    case = cases.get(b["case_code"])
    _move(batch_id, case, "out", qty, user)
    return db.batches.find_one({"_id": b["_id"]})


def purchases_for(case_code: str) -> list[dict]:
    return list(get_db().purchases.find({"case_code": case_code}).sort("at", 1))


def batches(query: dict | None = None) -> list[dict]:
    return list(get_db().batches.find(query or {}).sort("at", -1))
