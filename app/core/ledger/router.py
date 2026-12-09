from fastapi import APIRouter, Request

from app.core.ledger import service as ledger
from app.core.web import render

router = APIRouter()


@router.get("/ledger")
def ledger_page(request: Request, verify: int = 0, page: int = 1):
    page = max(page, 1)
    result = ledger.verify() if verify else None
    from app.core.ledger.plain import describe
    rows = ledger.recent(limit=100, skip=(page - 1) * 100)
    for r in rows:
        r["plain"] = describe(r)
    return render(request, "ledger.html", {"rows": rows, "result": result, "page": page})


@router.get("/api/ledger/verify")
def api_verify():
    return ledger.verify()


@router.get("/api/ledger")
def api_ledger(limit: int = 500, skip: int = 0):
    return ledger.recent(limit=min(limit, 2000), skip=skip)
