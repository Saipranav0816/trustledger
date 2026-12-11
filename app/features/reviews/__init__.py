"""Donor reviews: people who have actually given can rate the NGO and say how it went.
Shown on /reviews and on the home page. Only donors with at least one paid gift can post
(one review each; posting again updates it). Admins can hide a review. Own collection: reviews."""
from datetime import datetime, timezone
from pathlib import Path

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, Form, Request
from markupsafe import Markup

from app.core.auth.security import require_role
from app.core.web import go, render, templates
from app.db import get_db

router = APIRouter()


def now():
    return datetime.now(timezone.utc).isoformat()


def short_name(name: str) -> str:
    parts = (name or "").split()
    if not parts:
        return "A donor"
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0]}."


def has_given(user: dict | None) -> bool:
    if not user or user.get("role") != "donor":
        return False
    return get_db().donations.count_documents({"donor_id": user["id"], "status": "paid"}) > 0


def visible(limit: int = 0) -> list[dict]:
    cur = get_db().reviews.find({"hidden": {"$ne": True}}).sort("at", -1)
    return list(cur.limit(limit) if limit else cur)


def summary() -> dict:
    rows = visible()
    n = len(rows)
    avg = round(sum(r["rating"] for r in rows) / n, 1) if n else None
    return {"count": n, "average": avg, "stars": {s: sum(1 for r in rows if r["rating"] == s) for s in range(5, 0, -1)}}


def add_or_update(user: dict, rating: int, text: str, place: str = "") -> dict:
    doc = {"user_id": user["id"], "name": short_name(user.get("name", "")), "rating": rating,
           "text": text, "place": place[:40], "role": "Donor", "at": now(), "hidden": False}
    get_db().reviews.update_one({"user_id": user["id"]}, {"$set": doc}, upsert=True)
    return doc


@router.get("/reviews")
def page(request: Request, msg: str = "", err: str = ""):
    user = request.state.user
    mine = get_db().reviews.find_one({"user_id": user["id"]}) if user else None
    rows = list(get_db().reviews.find().sort("at", -1)) if user and user.get("role") == "admin" else visible()
    return render(request, "reviews.html", {"rows": rows, "s": summary(), "can_post": has_given(user), "mine": mine,
                                            "flash": msg or err or None, "flash_bad": bool(err)})


@router.post("/reviews")
def post(request: Request, rating: int = Form(...), text: str = Form(...), place: str = Form("")):
    user = request.state.user
    if not user:
        return go("/login")
    if not has_given(user):
        return go("/reviews", err="Reviews are open to donors after their first gift.")
    text = " ".join(text.split())
    if not 1 <= rating <= 5:
        return go("/reviews", err="Pick a rating from 1 to 5 stars.")
    if not 15 <= len(text) <= 600:
        return go("/reviews", err="Please write between 15 and 600 characters.")
    add_or_update(user, rating, text, place.strip())
    return go("/reviews", msg="Thank you. Your review is live.")


@router.post("/admin/reviews/{rid}/{action}")
def moderate(rid: str, action: str, user=Depends(require_role("admin"))):
    if action not in ("hide", "show"):
        return go("/reviews", err="Unknown action.")
    try:
        oid = ObjectId(rid)
    except InvalidId:
        return go("/reviews", err="Review not found.")
    res = get_db().reviews.update_one({"_id": oid}, {"$set": {"hidden": action == "hide", "moderated_by": user["name"]}})
    return go("/reviews", msg="Review hidden." if action == "hide" else "Review shown again.") if res.matched_count \
        else go("/reviews", err="Review not found.")


def home_slot(request, **_):
    rows = visible(3)
    if not rows:
        return ""
    return Markup(templates.get_template("reviews_home.html").render(rows=rows, s=summary()))



def bento_tile(request, **_):
    s = summary()
    if not s["count"]:
        return ""
    return Markup(f'<a class="tl-tile" href="/reviews" data-reveal><span class="tl-tile-k">Donor reviews</span>'
                  f'<span class="tl-tile-v">{s["average"]}<small>/5</small></span>'
                  f'<span class="tl-tile-s">From {s["count"]} donor{"s" if s["count"] != 1 else ""} who have given.</span></a>')

def register(app):
    from app.core.web import add_template_dir, register_nav, register_slot
    register_slot("home_bento", bento_tile)

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Reviews", "/reviews", ("public", "donor", "admin"))
    register_slot("home_reviews", home_slot)
