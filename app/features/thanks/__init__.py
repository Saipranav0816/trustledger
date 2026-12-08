"""Beneficiary thank-you (I3). Right after delivery is confirmed, the family can leave a short
thank-you (only with their consent). It appears on the need's page and the donors' trail pages,
and goes to donors' alert bells when the notify add-on is on. Own collection: thanks."""
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Form
from markupsafe import Markup

from app.core.auth.security import require_role
from app.core.web import go, templates
from app.db import get_db

router = APIRouter()


@router.post("/deliver/{code}/thanks")
def save(code: str, message: str = Form(...), consent: str = Form(""), user=Depends(require_role("coordinator", "admin"))):
    db = get_db()
    case = db.cases.find_one({"code": code})
    if not case:
        return go("/coordinator", err="Need not found.")
    message = message.strip()
    if not consent:
        return go(f"/deliver/{code}", err="The family must agree before their message is shared.")
    if not 3 <= len(message) <= 300:
        return go(f"/deliver/{code}", err="Keep the message between 3 and 300 characters.")
    if db.thanks.find_one({"case_code": code}):
        return go(f"/deliver/{code}", err="A thank-you was already saved for this need.")
    now = datetime.now(timezone.utc).isoformat()
    db.thanks.insert_one({"case_code": code, "message": message, "consent": True, "by": user["id"], "at": now})
    from app.features import is_on
    if is_on("notify"):
        for uid in db.donations.distinct("donor_id", {"case_code": code, "status": "paid"}):
            db.notifications.insert_one({"user_id": uid, "case_code": code, "step": "Thank-you",
                                         "message": f"The family says: “{message}”", "ledger_seq": None,
                                         "read": False, "emailed": False, "at": now})
    return go(f"/deliver/{code}", msg="Thank-you saved and shared with the donors.")


def _thanks(code):
    return get_db().thanks.find_one({"case_code": code, "consent": True})


def deliver_slot(request, case=None, st=None, **_):
    if not st or not st.get("confirm") or st["confirm"].get("method") == "paper":
        return ""
    t = _thanks(case["code"])
    return Markup(templates.get_template("thanks_form.html").render(case=case, t=t))


def public_slot(request, case=None, **_):
    t = _thanks(case["code"]) if case else None
    if not t:
        return ""
    return Markup(templates.get_template("thanks_show.html").render(t=t))


def register(app):
    from app.core.web import add_template_dir, register_slot

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_slot("deliver", deliver_slot)
    register_slot("case_main", public_slot)
    register_slot("trail", public_slot)
