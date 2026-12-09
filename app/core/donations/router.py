from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import JSONResponse

from app.core.auth.security import require_role
from app.core.donations import service as donations
from app.core.ledger import service as ledger
from app.core.web import go, render

router = APIRouter()


@router.post("/donate/{case_code}/order")
def create_order(case_code: str, amount: int = Form(...), user=Depends(require_role("donor"))):
    try:
        return donations.create_order(case_code, amount, user)
    except donations.DonationError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except Exception as e:  # Razorpay unreachable / bad keys
        return JSONResponse({"error": f"Could not reach Razorpay: {e}"}, status_code=502)


@router.post("/give/order")
def create_general_order(amount: int = Form(...), user=Depends(require_role("donor"))):
    try:
        return donations.create_general_order(amount, user)
    except donations.DonationError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    except Exception as e:
        return JSONResponse({"error": f"Could not reach Razorpay: {e}"}, status_code=502)


@router.post("/donate/verify")
def verify(razorpay_order_id: str = Form(...), razorpay_payment_id: str = Form(...),
           razorpay_signature: str = Form(...), user=Depends(require_role("donor"))):
    try:
        don = donations.confirm_payment(razorpay_order_id, razorpay_payment_id, razorpay_signature, user)
    except donations.DonationError as e:
        return go("/my-donations", err=str(e))
    return go(f"/receipt/{don['contribution_id']}")


@router.post("/donate/failed")
def failed(order_id: str = Form(...), reason: str = Form(""), user=Depends(require_role("donor"))):
    donations.mark_failed(order_id, reason or "payment failed")
    return {"ok": True}


@router.get("/receipt/{cid}")
def receipt(request: Request, cid: str):
    don = donations.get_by_contribution(cid)
    if not don or don["status"] != "paid":
        raise HTTPException(404, "No paid donation with this Contribution ID.")
    if don.get("kind") == "general":
        from app.core.fund import service as fund
        from app.db import get_db
        entry = get_db().ledger.find_one({"event": "fund.donation_paid", "facts.contribution_id": cid}, {"_id": 0})
        return render(request, "receipt.html", {"don": don, "entry": entry, "shares": fund.shares_of(cid)})
    entry = next((e for e in ledger.entries_for_case(don["case_code"])
                  if e["event"] == "donation.paid" and e["facts"].get("contribution_id") == cid), None)
    return render(request, "receipt.html", {"don": don, "entry": entry, "shares": []})


@router.get("/my-donations")
def my_donations(request: Request, user=Depends(require_role("donor")), msg: str = "", err: str = ""):
    return render(request, "my_donations.html", {"rows": donations.for_donor(user["id"]),
                                                 "flash": msg or err or None, "flash_bad": bool(err)})


# ---- Built-in DEMO gateway (used when no Razorpay keys are set) -------------------
def _own_demo_order(order_id: str, user: dict) -> dict:
    from app.db import get_db
    don = get_db().donations.find_one({"razorpay_order_id": order_id})
    if not don or don.get("gateway") != "demo" or don["donor_id"] != user["id"]:
        raise HTTPException(404, "No such demo order.")
    return don


@router.get("/donate/demo/{order_id}")
def demo_checkout(request: Request, order_id: str, user=Depends(require_role("donor"))):
    don = _own_demo_order(order_id, user)
    if don["status"] != "created":
        return go(f"/case/{don['case_code']}" if don.get("case_code") else "/give", err="This order is already finished.")
    return render(request, "demo_checkout.html", {"don": don})


@router.post("/donate/demo/{order_id}/pay")
def demo_pay(request: Request, order_id: str, outcome: str = Form("success"), user=Depends(require_role("donor"))):
    import secrets
    don = _own_demo_order(order_id, user)
    if outcome != "success":
        donations.mark_failed(order_id, "Demo payment failed (donor pressed Failure)")
        return go(f"/case/{don['case_code']}" if don.get("case_code") else "/give",
                  err="Demo payment failed. No donation was recorded.")
    payment_id = "pay_demo_" + secrets.token_hex(7)
    # The "gateway" signs; the same /donate/verify path then checks the signature.
    return render(request, "demo_return.html", {
        "fields": {"razorpay_order_id": order_id, "razorpay_payment_id": payment_id,
                   "razorpay_signature": donations.demo_sign(order_id, payment_id)}})
