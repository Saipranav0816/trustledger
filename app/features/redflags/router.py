from fastapi import APIRouter, Depends, Request
from markupsafe import Markup, escape

from app.core.auth.security import require_role
from app.core.web import render
from app.db import get_db

router = APIRouter()


@router.get("/admin/flags")
def flags_page(request: Request, user=Depends(require_role("admin"))):
    rows = list(get_db().flags.find().sort([("status", 1), ("at", -1)]))
    return render(request, "redflags_list.html", {"rows": rows})


def admin_banner(request, **_):
    n = get_db().flags.count_documents({"status": "open"})
    if not n:
        return ""
    return Markup(f'<a href="/admin/flags" class="flash is-bad" style="text-decoration:none;justify-content:space-between">'
                  f'<span>🚩 <b>{escape(n)} open flag{"s" if n != 1 else ""}.</b> A need with an open flag cannot be closed.</span><b>Review →</b></a>')
