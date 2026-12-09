"""Shared Jinja2 setup plus the two plug-in points add-ons may use:

* nav links:   register_nav(label, href, roles)  -> shown in the top bar
* page slots:  register_slot(slot_name, fn)      -> fn(request, **ctx) returns HTML

Core templates render `{{ slot('receipt', contribution_id=...) }}`; with no add-on
registered the slot is empty, so switching an add-on off never breaks a page.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from app.core.privacy import mask_name, mask_phone

TEMPLATE_DIRS = [str(Path(__file__).parent / "templates")]
templates = Jinja2Templates(directory=TEMPLATE_DIRS)

_nav: list[dict] = []
_slots: dict[str, list] = {}
_inbox: list = []

IST = timezone(timedelta(hours=5, minutes=30))


def register_nav(label: str, href: str, roles: tuple[str, ...] = ("public",)) -> None:
    _nav.append({"label": label, "href": href, "roles": roles})


def register_slot(name: str, fn) -> None:
    _slots.setdefault(name, []).append(fn)


def register_inbox(fn) -> None:
    """fn(user) -> list of extra Today-inbox tasks from an add-on. Each task is a dict with
    title, level (green/amber/yellow/red), since (ISO time), body (HTML) and actions (HTML)."""
    _inbox.append(fn)


def inbox_extra(user: dict) -> list[dict]:
    out = []
    for fn in _inbox:
        try:
            for t in fn(user) or []:
                out.append({"kind": "addon", "case": None, "checks": [], **t})
        except Exception:  # an add-on must never break the inbox
            continue
    return out


def add_template_dir(path: str) -> None:
    if path not in TEMPLATE_DIRS:
        TEMPLATE_DIRS.append(path)
        templates.env.loader.searchpath.append(path)


def reset_plugins() -> None:
    """Forget all nav links and slots (called when the app is (re)built)."""
    _nav.clear()
    _slots.clear()
    _inbox.clear()


def nav_for(role: str | None) -> list[dict]:
    r = role or "public"
    return [n for n in _nav if "public" in n["roles"] or r in n["roles"]]


def _slot(request, name: str, **ctx):
    out = []
    for fn in _slots.get(name, []):
        try:
            out.append(str(fn(request, **ctx) or ""))
        except Exception:  # an add-on slot must never break a core page
            continue
    return Markup("".join(out))


def ist(value) -> str:
    if not value:
        return ""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")


def rupees(value) -> str:
    try:
        n = int(value or 0)
    except (TypeError, ValueError):
        return str(value)
    s = str(abs(n))
    if len(s) > 3:  # Indian grouping 12,34,567
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + "₹" + s


templates.env.filters["mask_name"] = mask_name
templates.env.filters["mask_phone"] = mask_phone
templates.env.filters["ist"] = ist
templates.env.filters["rupees"] = rupees
templates.env.globals["nav_for"] = nav_for


def render(request, name: str, ctx: dict | None = None, status_code: int = 200):
    ctx = dict(ctx or {})
    ctx.setdefault("user", getattr(request.state, "user", None))
    ctx["request"] = request
    ctx["slot"] = lambda slot_name, **kw: _slot(request, slot_name, **kw)
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)


def go(path: str, msg: str | None = None, err: str | None = None):
    """Redirect after a form post, carrying a message safely in the query string."""
    from urllib.parse import urlencode

    from fastapi.responses import RedirectResponse

    q = {k: v for k, v in (("msg", msg), ("err", err)) if v}
    sep = "&" if "?" in path else "?"
    return RedirectResponse(path + (sep + urlencode(q) if q else ""), status_code=303)
