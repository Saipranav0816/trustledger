from fastapi import APIRouter, Depends, Form, Request

from app.core.auth.security import require_role
from app.core.donations import service as donations
from app.core.fund import service as fund
from app.core.web import go, render

router = APIRouter()


@router.get("/give")
def give_page(request: Request, msg: str = "", err: str = ""):
    return render(request, "give.html", {"t": fund.totals(), "gateway": donations.gateway(),
                                         "flash": msg or err or None, "flash_bad": bool(err)})


@router.get("/admin/fund")
def admin_page(request: Request, user=Depends(require_role("admin")), msg: str = "", err: str = ""):
    return render(request, "fund_admin.html", {"t": fund.totals(), "needs": fund.suggestions(),
                                               "gifts": list(reversed(fund.gifts())), "me": user,
                                               "flash": msg or err or None, "flash_bad": bool(err)})


@router.post("/admin/fund/allocate")
def allocate(case_code: str = Form(...), amount: int = Form(...), user=Depends(require_role("admin"))):
    try:
        made = fund.allocate(case_code, amount, user)
    except fund.FundError as e:
        return go("/admin/fund", err=str(e))
    total = sum(s["amount"] for s in made)
    return go("/admin/fund", msg=f"₹{total:,} locked to {case_code} from {len(made)} donor gift{"" if len(made) == 1 else "s"}. Each donor can now follow it.")
