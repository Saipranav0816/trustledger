from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response

from app.core.auth.security import require_role
from app.core.cases import service as cases
from app.core.files import FileError
from app.core.inventory import service as inv
from app.core.web import go, render

router = APIRouter()


@router.get("/admin/purchase/{code}")
def purchase_page(request: Request, code: str, user=Depends(require_role("admin")), err: str = ""):
    case = cases.get(code)
    if not case:
        raise HTTPException(404, "Case not found")
    return render(request, "purchase.html", {"case": case, "purchases": inv.purchases_for(code),
                                             "labels": cases.STATE_LABEL, "flash": err or None, "flash_bad": True})


@router.post("/admin/purchase/{code}")
async def purchase(request: Request, code: str, vendor: str = Form(...), invoice_no: str = Form(...),
                   amount: int = Form(...), invoice: UploadFile = File(...), dispatch: str = Form(""),
                   user=Depends(require_role("admin"))):
    form = await request.form()
    items = [{"name": n, "qty": q or 0} for n, q in zip(form.getlist("item_name"), form.getlist("item_qty"))]
    try:
        inv.record_purchase(code, vendor, invoice_no, amount, items, (await invoice.read(8 * 1024 * 1024 + 1), invoice.filename),
                            user, dispatch=bool(dispatch))
    except (inv.InventoryError, FileError, ValueError) as e:
        return go(f"/admin/purchase/{code}", err=str(e))
    return go("/admin", msg=f"Purchase recorded for {code}. Items are in stock and dispatched to the case.")


@router.get("/admin/stock")
def stock_page(request: Request, user=Depends(require_role("admin")), msg: str = "", err: str = ""):
    return render(request, "stock.html", {"batches": inv.batches(), "flash": msg or err or None,
                                          "flash_bad": bool(err)})


@router.post("/admin/stock/{batch_id}/out")
def stock_out(batch_id: str, qty: int = Form(...), user=Depends(require_role("admin"))):
    try:
        inv.stock_out(batch_id, qty, user)
    except inv.InventoryError as e:
        return go("/admin/stock", err=str(e))
    return go("/admin/stock", msg=f"{qty} dispatched from {batch_id}.")


@router.get("/uploads/{name}")
def uploaded_file(request: Request, name: str):
    # Public copies (pub_*) have EXIF stripped. Originals keep exact GPS: staff only.
    from app.core.files import is_public
    user = request.state.user
    # Offline intake images have their own owner-scoped endpoint.
    if name.startswith("intake_"):
        raise HTTPException(404, "Not found")
    staff = bool(user and user["role"] in ("admin", "coordinator"))
    if (not is_public(name) or name.lower().endswith(".pdf")) and not staff:
        raise HTTPException(404, "Not found")
    from app.core.files import read_file
    import mimetypes
    data = read_file(name)
    if data is None:
        raise HTTPException(404, "Not found")
    mt = mimetypes.guess_type(name)[0] or "application/octet-stream"
    headers = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
    if name.lower().endswith(".pdf"):
        headers["Content-Disposition"] = 'attachment; filename="evidence.pdf"'
    return Response(data, media_type=mt, headers=headers)
