"""Voice need entry. The field coordinator taps the mic and says the need in Kannada, Hindi or
English. The browser's free Web Speech API turns speech into text (needs Chrome/Edge and internet);
POST /voice/parse picks out the beneficiary, phone, village and items, and the page fills the
normal "Post a need" form for the coordinator to check before submitting. Nothing is saved by this
add-on. Typing or pasting the sentence into the box works too (no microphone needed).
Reads (never writes) the catalogue add-on's `catalog_items` collection if it exists, so items the
team added are recognised too."""
from pathlib import Path

from fastapi import APIRouter, Body, Depends
from markupsafe import Markup

from app.core.auth.security import require_role
from app.core.web import templates

from .parse import parse

router = APIRouter()


@router.post("/voice/parse")
def voice_parse(payload: dict = Body(...), user=Depends(require_role("coordinator", "admin"))):
    text = str(payload.get("text", ""))[:2000]
    return parse(text, _catalog())


def _catalog() -> list[dict]:
    from app.db import get_db
    try:
        return list(get_db().catalog_items.find({"status": "approved"}, {"_id": 0, "name": 1, "aliases": 1, "ref_price": 1}))
    except Exception:
        return []


def form_slot(request, **_):
    return Markup(templates.get_template("voice_box.html").render())


def register(app):
    from app.core.web import add_template_dir, register_slot

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_slot("need_form", form_slot)
