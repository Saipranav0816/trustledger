from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile

from app.core.auth.security import require_role
from app.core.cases import service as cases
from app.core.files import FileError
from app.core.inventory import service as inv
from app.core.proofs import service as proofs
from app.core.web import go, render
from app.flags import flags_for, resolve_flag

router = APIRouter()
STAFF = ("coordinator", "admin")


def _float(v):
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


@router.get("/deliver/{code}")
def deliver_page(request: Request, code: str, user=Depends(require_role(*STAFF)), msg: str = "", err: str = ""):
    case = cases.get(code)
    if not case:
        raise HTTPException(404, "Case not found")
    return render(request, "deliver.html", {"case": case, "st": proofs.status(case), "labels": cases.STATE_LABEL,
                                            "flash": msg or err or None, "flash_bad": bool(err)})


@router.post("/deliver/{code}/photo")
async def deliver_photo(code: str, photo: UploadFile = File(...), lat: str = Form(""), lng: str = Form(""),
                        user=Depends(require_role(*STAFF))):
    try:
        proofs.upload_photo(code, await photo.read(), photo.filename, user, _float(lat), _float(lng))
    except (proofs.ProofError, FileError) as e:
        return go(f"/deliver/{code}", err=str(e))
    return go(f"/deliver/{code}", msg="Delivery photo saved.")


@router.post("/deliver/{code}/send-otp")
def deliver_send_otp(code: str, user=Depends(require_role(*STAFF))):
    try:
        proofs.send_otp(code, user)
    except proofs.ProofError as e:
        return go(f"/deliver/{code}", err=str(e))
    return go(f"/deliver/{code}", msg="Code sent to the beneficiary's phone (simulated SMS). Ask them to read it out.")


@router.post("/deliver/{code}/verify-otp")
def deliver_verify_otp(code: str, otp: str = Form(...), user=Depends(require_role(*STAFF))):
    try:
        proofs.verify_otp(code, otp, user)
    except proofs.ProofError as e:
        return go(f"/deliver/{code}", err=str(e))
    return go(f"/deliver/{code}", msg="Beneficiary confirmed delivery.")


@router.get("/sms-inbox")
def sms_inbox(request: Request, user=Depends(require_role(*STAFF))):
    return render(request, "sms_inbox.html", {"rows": proofs.sms_inbox()})


@router.get("/admin/review/{code}")
def review_page(request: Request, code: str, user=Depends(require_role("admin")), msg: str = "", err: str = ""):
    case = cases.get(code)
    if not case:
        raise HTTPException(404, "Case not found")
    return render(request, "review.html", {
        "case": case, "st": proofs.status(case), "purchases": inv.purchases_for(code),
        "photos": proofs.photos(code), "flags": flags_for(case["id"]), "labels": cases.STATE_LABEL,
        "flash": msg or err or None, "flash_bad": bool(err)})


@router.post("/admin/review/{code}/close")
def close(code: str, user=Depends(require_role("admin"))):
    try:
        proofs.close(code, user)
    except proofs.ProofError as e:
        return go(f"/admin/review/{code}", err=str(e))
    return go("/admin", msg=f"{code} verified and closed.")


@router.post("/admin/review/{code}/send-back")
def send_back(code: str, reason: str = Form(""), user=Depends(require_role("admin"))):
    try:
        proofs.send_back(code, reason, user)
    except proofs.ProofError as e:
        return go(f"/admin/review/{code}", err=str(e))
    return go("/admin", msg=f"{code} sent back to the coordinator for new proof.")


@router.post("/admin/flags/{flag_id}/resolve")
def resolve(flag_id: str, code: str = Form(...), note: str = Form(""), user=Depends(require_role("admin"))):
    try:
        resolve_flag(flag_id, note, user)
    except ValueError as e:
        return go(f"/admin/review/{code}", err=str(e))
    return go(f"/admin/review/{code}", msg="Flag resolved with a note on the ledger.")
