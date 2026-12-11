"""Admin 2FA (T4): after the password, admins enter a 6-digit code from any authenticator app
(Google Authenticator, Microsoft Authenticator, Aegis...). First login shows a QR to set it up.
Uses pyotp (TOTP, free, offline). Own collection: twofa. Hooks into core's post_login_hooks."""
import base64
import io
from pathlib import Path

import pyotp
from bson import ObjectId
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.config import get_settings
from app.core.auth.security import COOKIE, make_token, read_token
from app.core.web import render
from app.db import get_db

router = APIRouter()
HOME = {"admin": "/admin", "coordinator": "/coordinator", "donor": "/needs"}


def hook(user):
    if user["role"] != "admin":
        return None
    row = get_db().twofa.find_one({"user_id": user["id"], "active": True})
    return "/2fa" if row else "/2fa/setup"


def _pending_user(request: Request) -> dict:
    data = read_token(request.cookies.get(COOKIE, "")) or {}
    if not data.get("pending"):
        raise HTTPException(403, "Log in with your password first.")
    user = get_db().users.find_one({"_id": ObjectId(data["sub"])})
    if not user:
        raise HTTPException(403, "Log in again.")
    user["id"] = str(user["_id"])
    return user


def _done(user):
    resp = RedirectResponse(HOME.get(user["role"], "/"), status_code=303)
    resp.set_cookie(COOKIE, make_token(user["id"], user["role"]), httponly=True, samesite="lax", secure=(get_settings().production_mode or get_settings().secure_cookies))
    return resp


def _qr(uri: str) -> str:
    import qrcode
    buf = io.BytesIO()
    qrcode.make(uri, box_size=6, border=2).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


@router.get("/2fa/setup")
def setup_page(request: Request, error: str = ""):
    user = _pending_user(request)
    db = get_db()
    row = db.twofa.find_one({"user_id": user["id"]})
    if row and row.get("active"):
        return RedirectResponse("/2fa", status_code=303)
    if not row:
        db.twofa.insert_one({"user_id": user["id"], "secret": pyotp.random_base32(), "active": False})
        row = db.twofa.find_one({"user_id": user["id"]})
    uri = pyotp.TOTP(row["secret"]).provisioning_uri(name=user["email"], issuer_name="TrustLedger")
    return render(request, "twofa.html", {"setup": True, "qr": _qr(uri), "secret": row["secret"], "error": error,
                                          "user": None})


@router.get("/2fa")
def code_page(request: Request, error: str = ""):
    _pending_user(request)
    return render(request, "twofa.html", {"setup": False, "error": error, "user": None})


@router.post("/2fa")
def check(request: Request, code: str = Form(...)):
    user = _pending_user(request)
    db = get_db()
    row = db.twofa.find_one({"user_id": user["id"]})
    if not row or not pyotp.TOTP(row["secret"]).verify(code.strip(), valid_window=1):
        target = "/2fa" if row and row.get("active") else "/2fa/setup"
        return RedirectResponse(f"{target}?error=Wrong+code,+try+again.", status_code=303)
    if not row.get("active"):
        db.twofa.update_one({"_id": row["_id"]}, {"$set": {"active": True}})
    return _done(user)


def register(app):
    from app.core.auth.security import post_login_hooks
    from app.core.web import add_template_dir

    if hook not in post_login_hooks:
        post_login_hooks.append(hook)
    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
