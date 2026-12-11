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
    from app.core.witnesses import service as witnesses
    return render(request, "deliver.html", {"case": case, "st": proofs.status(case), "labels": cases.STATE_LABEL,
                                            "witnesses": witnesses.for_village(case["beneficiary"]["village"]),
                                            "methods": proofs.METHODS,
                                            "flash": msg or err or None, "flash_bad": bool(err)})


@router.post("/deliver/{code}/photo")
async def deliver_photo(code: str, photo: UploadFile = File(...), lat: str = Form(""), lng: str = Form(""), capture_source: str = Form("file-or-camera-picker"),
                        user=Depends(require_role(*STAFF))):
    try:
        proofs.upload_photo(code, await photo.read(8 * 1024 * 1024 + 1), photo.filename, user, _float(lat), _float(lng), capture_source=capture_source)
    except (proofs.ProofError, FileError) as e:
        return go(f"/deliver/{code}", err=str(e))
    return go(f"/deliver/{code}", msg="Delivery photo saved.")


@router.post("/deliver/{code}/send-otp")
def deliver_send_otp(code: str, method: str = Form("beneficiary"), witness_id: str = Form(""),
                     user=Depends(require_role(*STAFF))):
    try:
        proofs.send_otp(code, user, method, witness_id or None)
    except proofs.ProofError as e:
        return go(f"/deliver/{code}", err=str(e))
    who = "the village witness" if method == "witness" else "the beneficiary"
    return go(f"/deliver/{code}", msg=f"Code sent to {who} (simulated SMS). Ask them to read it out.")


@router.post("/deliver/{code}/paper")
async def deliver_paper(code: str, slip: UploadFile = File(...), note: str = Form(""),
                        user=Depends(require_role(*STAFF))):
    try:
        proofs.upload_paper_ack(code, await slip.read(8 * 1024 * 1024 + 1), slip.filename, user, note)
    except (proofs.ProofError, FileError) as e:
        return go(f"/deliver/{code}", err=str(e))
    return go(f"/deliver/{code}", msg="Paper slip saved. A yellow LOW_PROOF flag was raised; an admin will call or visit before closing.")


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
        "checks": proofs.checks(case, user), "methods": proofs.METHODS,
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


@router.post("/admin/close-all-clean")
def close_all_clean(user=Depends(require_role("admin"))):
    done, skipped = proofs.close_all_clean(user)
    if not done:
        return go("/admin", err="No all-green cases to close. Open each amber/red case to review it.")
    return go("/admin", msg=f"Closed {len(done)} all-green need{'' if len(done) == 1 else 's'}: {', '.join(done)}. Each close is on the ledger."
              + (f" {len(skipped)} need a manual look." if skipped else ""))


@router.post("/admin/spot-check/{code}")
def spot_check(code: str, outcome: str = Form(...), note: str = Form(""), user=Depends(require_role("admin"))):
    try:
        proofs.spot_check_done(code, outcome, note, user)
    except proofs.ProofError as e:
        return go("/admin", err=str(e))
    return go("/admin", msg=f"Spot check for {code} recorded on the ledger.")
