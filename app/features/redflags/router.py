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
    return Markup(f'<a href="/admin/flags" class="block border-4 p-3 mb-4 font-black bad" '
                  f'style="border-color:#b91c1c">⚑ {escape(n)} open red flag(s). Cases with open flags cannot be closed. Review →</a>')
