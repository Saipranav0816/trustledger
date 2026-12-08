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
    entry = next((e for e in ledger.entries_for_case(don["case_code"])
                  if e["event"] == "donation.paid" and e["facts"].get("contribution_id") == cid), None)
    return render(request, "receipt.html", {"don": don, "entry": entry})


@router.get("/my-donations")
def my_donations(request: Request, user=Depends(require_role("donor")), msg: str = "", err: str = ""):
    return render(request, "my_donations.html", {"rows": donations.for_donor(user["id"]),
                                                 "flash": msg or err or None, "flash_bad": bool(err)})
