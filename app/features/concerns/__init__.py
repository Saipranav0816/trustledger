"""Raise a Concern (I4): anyone can raise a concern on a need; an admin answers publicly.
Both question and answer are written to the public ledger. Own collection: concerns."""
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from markupsafe import Markup, escape

from app.core.auth.security import require_role
from app.core.cases import service as cases
from app.core.ledger import service as ledger
from app.core.web import go, render, templates
from app.db import get_db

router = APIRouter()


def now():
    return datetime.now(timezone.utc).isoformat()


@router.post("/case/{code}/concern")
def raise_concern(request: Request, code: str, text: str = Form(...), name: str = Form("")):
    case = cases.get(code)
    if not case or case["state"] in (cases.PENDING, cases.REJECTED):
        raise HTTPException(404, "No such need.")
    text = text.strip()
    if not 10 <= len(text) <= 1000:
        return go(f"/case/{code}", err="Please write between 10 and 1000 characters.")
    user = request.state.user
    doc = {"case_code": code, "text": text, "by_name": (user["name"] if user else name.strip()[:60]) or "Anonymous",
           "by_user": user["id"] if user else None, "status": "open", "at": now()}
    doc["_id"] = get_db().concerns.insert_one(doc).inserted_id
    ledger.append("concern.raised", case_code=code, extra={"concern_id": str(doc["_id"]), "text": text[:300]},
                  actor=ledger.actor_of(user) if user else "public")
    return go(f"/case/{code}", err=None, msg="Thank you. Your concern is public and an admin must answer it.")


@router.get("/admin/concerns")
def admin_page(request: Request, user=Depends(require_role("admin")), msg: str = "", err: str = ""):
    rows = list(get_db().concerns.find().sort([("status", -1), ("at", 1)]))
    return render(request, "concerns_admin.html", {"rows": rows, "flash": msg or err or None, "flash_bad": bool(err)})


@router.post("/admin/concerns/{cid}/answer")
def answer(cid: str, answer: str = Form(...), user=Depends(require_role("admin"))):
    answer = answer.strip()
    if len(answer) < 10:
        return go("/admin/concerns", err="Write a real answer (10+ characters).")
    db = get_db()
    c = db.concerns.find_one({"_id": ObjectId(cid)})
    if not c or c["status"] != "open":
        return go("/admin/concerns", err="Concern not found or already answered.")
    db.concerns.update_one({"_id": c["_id"]}, {"$set": {"status": "answered", "answer": answer,
                                                        "answered_by": user["name"], "answered_at": now()}})
    ledger.append("concern.answered", case_code=c["case_code"], extra={"concern_id": cid, "answer": answer[:300]},
                  actor=ledger.actor_of(user))
    return go("/admin/concerns", msg="Answer published on the need's page and the ledger.")


def unanswered_count(older_than_days: int = 0) -> int:
    q = {"status": "open"}
    if older_than_days:
        from datetime import timedelta
        q["at"] = {"$lt": (datetime.now(timezone.utc) - timedelta(days=older_than_days)).isoformat()}
    return get_db().concerns.count_documents(q)


def case_main_slot(request, case=None, **_):
    rows = list(get_db().concerns.find({"case_code": case["code"]}).sort("at", 1))
    return Markup(templates.get_template("concerns_case.html").render(rows=rows, case=case))


def case_side_slot(request, case=None, **_):
    if case["state"] in (cases.PENDING, cases.REJECTED):
        return ""
    return Markup(templates.get_template("concerns_form.html").render(case=case, user=request.state.user))


def admin_banner(request, **_):
    n = unanswered_count()
    if not n:
        return ""
    return Markup(f'<a href="/admin/concerns" class="flash" style="text-decoration:none;justify-content:space-between;background:var(--warn-soft);color:var(--warn-text)">'
                  f'<span>💬 <b>{escape(n)} public question{"s" if n != 1 else ""}</b> waiting for your answer.</span><b>Answer →</b></a>')


def register(app):
    from app.core.web import add_template_dir, register_nav, register_slot

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Concerns", "/admin/concerns", ("admin",))
    register_slot("case_main", case_main_slot)
    register_slot("case_side", case_side_slot)
    register_slot("admin_top", admin_banner)
