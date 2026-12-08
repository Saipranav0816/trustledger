from fastapi import APIRouter, Depends, Form, Request

from app.core.auth.security import require_role
from app.core.web import go, render
from app.core.witnesses import service as w

router = APIRouter()


@router.get("/admin/witnesses")
def page(request: Request, user=Depends(require_role("admin")), msg: str = "", err: str = ""):
    return render(request, "witnesses.html", {"rows": w.all_witnesses(), "roles": w.ROLES,
                                              "flash": msg or err or None, "flash_bad": bool(err)})


@router.post("/admin/witnesses")
def add(name: str = Form(...), phone: str = Form(...), role: str = Form(...), village: str = Form(...),
        user=Depends(require_role("admin"))):
    try:
        w.add(name, phone, role, village, user)
    except w.WitnessError as e:
        return go("/admin/witnesses", err=str(e))
    return go("/admin/witnesses", msg=f"Witness added for {village}.")


@router.post("/admin/witnesses/{wid}/remove")
def remove(wid: str, user=Depends(require_role("admin"))):
    try:
        w.deactivate(wid, user)
    except w.WitnessError as e:
        return go("/admin/witnesses", err=str(e))
    return go("/admin/witnesses", msg="Witness removed.")
