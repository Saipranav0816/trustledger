from fastapi import APIRouter, Depends, Form, HTTPException, Request
from pydantic import ValidationError

from app.core.auth.security import require_role
from app.core.cases import service as cases
from app.core.cases.models import NeedIn
from app.core.ledger import service as ledger
from app.core.web import go, render

router = APIRouter()


def _errors(e: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors())


def _open_flag_counts() -> dict:
    from app.db import get_db
    counts: dict = {}
    for f in get_db().flags.find({"status": "open"}):
        counts[f["case_code"]] = counts.get(f["case_code"], 0) + 1
    return counts


def _coordinator_page(request, user, error=None, flash=None, form=None):
    mine = cases.list_cases({"created_by": user["id"]})
    deliver = cases.list_cases({"state": cases.ALLOCATED})
    return render(request, "coordinator.html", {"mine": mine, "deliver": deliver, "error": error, "flash": flash,
                                                 "form": form or {}, "labels": cases.STATE_LABEL},
                  400 if error else 200)


@router.get("/coordinator")
def coordinator_home(request: Request, user=Depends(require_role("coordinator", "admin")), msg: str = ""):
    return _coordinator_page(request, user, flash=msg or None)


@router.post("/needs/new")
async def post_need(request: Request, user=Depends(require_role("coordinator", "admin"))):
    form = await request.form()
    names, qtys, costs = form.getlist("item_name"), form.getlist("item_qty"), form.getlist("item_cost")
    items = [{"name": n, "qty": q or 0, "unit_cost": c or 0}
             for n, q, c in zip(names, qtys, costs) if n.strip()]
    data = {
        "title": form.get("title", ""), "description": form.get("description", ""),
        "beneficiary": {"name": form.get("ben_name", ""), "phone": form.get("ben_phone", ""),
                        "village": form.get("ben_village", "")},
        "items": items, "lat": form.get("lat") or None, "lng": form.get("lng") or None,
    }
    try:
        need = NeedIn.model_validate(data)
        case = cases.create(need, user)
    except ValidationError as e:
        return _coordinator_page(request, user, error=_errors(e), form=dict(form))
    except cases.CaseError as e:
        return _coordinator_page(request, user, error=str(e), form=dict(form))
    return go("/coordinator", msg=f"Need {case['code']} posted. It now waits for admin approval.")


@router.get("/admin")
def admin_home(request: Request, user=Depends(require_role("admin")), msg: str = "", err: str = ""):
    from app.core import inbox
    return render(request, "admin.html", {
        "inbox": inbox.build(user),
        "all_cases": cases.list_cases(),
        "labels": cases.STATE_LABEL,
        "open_flags": _open_flag_counts(),
        "now_hour": __import__("datetime").datetime.now(__import__("datetime").timezone(__import__("datetime").timedelta(hours=5, minutes=30))).hour,
        "flash": msg or err or None, "flash_bad": bool(err),
    })


@router.post("/admin/cases/{case_id}/approve")
def approve(case_id: str, cap: int = Form(...), user=Depends(require_role("admin"))):
    try:
        c = cases.approve(case_id, cap, user)
    except cases.CaseError as e:
        return go("/admin", err=str(e))
    return go("/admin", msg=f"Approved {c['code']} with a cap of ₹{int(c['cap'] or 0):,}.")


@router.post("/admin/cases/{case_id}/reject")
def reject(case_id: str, reason: str = Form(""), user=Depends(require_role("admin"))):
    try:
        c = cases.reject(case_id, reason, user)
    except cases.CaseError as e:
        return go("/admin", err=str(e))
    return go("/admin", msg=f"Rejected {c['code']}.")


@router.get("/needs")
def needs(request: Request):
    open_cases = cases.list_cases({"state": {"$in": list(cases.OPEN_FOR_DONATIONS)}})
    done = cases.list_cases({"state": {"$in": [cases.ALLOCATED, cases.PROOF_SUBMITTED, cases.CLOSED]}})
    return render(request, "needs.html", {"open_cases": open_cases, "done": done, "labels": cases.STATE_LABEL})


@router.get("/case/{code}")
def case_page(request: Request, code: str):
    case = cases.get(code)
    staff = request.state.user and request.state.user["role"] in ("admin", "coordinator")
    if not case or (case["state"] in (cases.PENDING, cases.REJECTED) and not staff):
        raise HTTPException(404, "No such need.")
    from app.core.donations import service as donations
    from app.core.inventory import service as inv
    from app.core.proofs import service as proofs
    return render(request, "case.html", {
        "purchases": inv.purchases_for(case["code"]), "photos": proofs.photos(case["code"]),
        "otps": proofs.otps_verified(case["code"]),
        "case": case, "entries": ledger.entries_for_case(case["code"]), "labels": cases.STATE_LABEL,
        "open": case["state"] in cases.OPEN_FOR_DONATIONS, "remaining": donations.remaining(case),
        "gateway": donations.gateway(), "donors": len(donations.for_case(case["id"])),
        "flash": request.query_params.get("err"), "flash_bad": True})


@router.get("/api/cases")
def api_cases():
    out = []
    for c in cases.list_cases({"state": {"$nin": [cases.PENDING, cases.REJECTED]}}):
        out.append({"code": c["code"], "title": c["title"], "state": c["state"], "cap": c["cap"],
                    "raised": c["raised"], "spent": c["spent"], "village": c["beneficiary"]["village"],
                    # rounded to ~1 km so a beneficiary's house cannot be located (DPDP)
                    "lat": round(c["lat"], 2), "lng": round(c["lng"], 2)})
    return out


@router.post("/admin/cases/{case_id}/undo-auto")
def undo_auto(case_id: str, user=Depends(require_role("admin"))):
    try:
        c = cases.undo_auto_approval(case_id, user)
    except cases.CaseError as e:
        return go("/admin", err=str(e))
    return go("/admin", msg=f"Auto-approval of {c['code']} undone. It is back in the approval queue.")


@router.post("/admin/approve-clean")
async def approve_clean(request: Request, user=Depends(require_role("admin"))):
    """Bulk approve the ticked pending needs at cap = estimate. Each is a normal, separately
    ledgered approval; needs you posted yourself are skipped (separation of duties)."""
    form = await request.form()
    done, skipped = [], []
    for cid in form.getlist("case_id"):
        c = cases.get(cid)
        try:
            cases.approve(cid, c["estimate"] if c else 0, user)
            done.append(c["code"])
        except (cases.CaseError, TypeError):
            skipped.append(c["code"] if c else cid)
    if not done:
        return go("/admin", err="Nothing approved. Tick needs posted by someone else.")
    return go("/admin", msg=f"Approved {len(done)}: {', '.join(done)} (cap = estimate)."
              + (f" Skipped {', '.join(skipped)}." if skipped else ""))
