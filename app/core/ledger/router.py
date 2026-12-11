from fastapi import APIRouter, Request

from app.core.ledger import service as ledger
from app.core.web import render
from app.db import get_db

router = APIRouter()

def staff(request):
    user = request.state.user
    return bool(user and user["role"] in ("admin", "coordinator"))

def public_entry(e, public_codes):
    facts = {k: v for k, v in (e.get("facts") or {}).items()
             if k in ("amount", "cap", "estimate", "qty", "qty_in", "spent", "released")
             and type(v) in (int, float)}
    from app.core.ledger.plain import who
    return {k: e.get(k) for k in ("seq", "event", "at", "hash", "prev_hash")} | {
        "case_code": e.get("case_code") if e.get("case_code") in public_codes else None,
        "facts": facts, "extra": {}, "actor": who(e.get("actor", "")),
    }

def public_result(result):
    if not result: return result
    return {**result, "reason": "Ledger or record reconciliation failed." if not result["ok"] else None,
            "problems": [{"seq": p["seq"], "reason": "Integrity discrepancy; authorized staff can review details."}
                         for p in result["problems"]]}

def public_codes():
    return set(get_db().cases.distinct("code", {"state":{"$nin":["PENDING","REJECTED"]}}))


@router.get("/ledger")
def ledger_page(request: Request, verify: int = 0, page: int = 1):
    page = max(page, 1)
    result = ledger.verify() if verify else None
    from app.core.ledger.plain import describe
    rows = ledger.recent(limit=100, skip=(page - 1) * 100)
    if not staff(request):
        codes = public_codes()
        rows = [public_entry(r, codes) for r in rows]
        result = public_result(result)
    for r in rows:
        r["plain"] = describe(r)
        if not staff(request):
            r["plain"]["who"] = r["actor"]
    return render(request, "ledger.html", {"rows": rows, "result": result, "page": page})


@router.get("/api/ledger/verify")
def api_verify(request: Request):
    result = ledger.verify()
    return result if staff(request) else public_result(result)


@router.get("/api/ledger")
def api_ledger(request: Request, limit: int = 500, skip: int = 0):
    rows = ledger.recent(limit=max(1, min(limit, 2000)), skip=max(0, skip))
    if staff(request): return rows
    codes = public_codes()
    return [public_entry(r, codes) for r in rows]
