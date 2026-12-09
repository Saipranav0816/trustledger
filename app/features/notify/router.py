from fastapi import APIRouter, Depends, Request
from markupsafe import Markup

from app.core.auth.security import require_role
from app.core.web import render
from app.db import get_db

router = APIRouter()


@router.get("/notifications")
def page(request: Request, user=Depends(require_role("donor", "coordinator", "admin"))):
    db = get_db()
    rows = list(db.notifications.find({"user_id": user["id"]}).sort("at", -1).limit(100))
    db.notifications.update_many({"user_id": user["id"], "read": False}, {"$set": {"read": True}})
    return render(request, "notifications.html", {"rows": rows})


def bell(request, **_):
    user = getattr(request.state, "user", None)
    if not user or user["role"] != "donor":
        return ""
    n = get_db().notifications.count_documents({"user_id": user["id"], "read": False})
    badge = f' <b>{n}</b>' if n else ""
    return Markup(f'<a href="/notifications" title="Impact alerts" class="badge {"b-info" if n else "b-plain"}" '
                  f'style="min-height:34px;text-decoration:none">🔔{badge}</a>')
