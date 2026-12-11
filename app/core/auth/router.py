from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.core.auth import service
from app.config import get_settings
from app.core.auth.hardening import login_allowed
from app.core.auth.security import COOKIE, make_token, post_login_hooks
from app.core.web import render

router = APIRouter()

HOME_BY_ROLE = {"admin": "/admin", "coordinator": "/coordinator", "donor": "/needs"}


def _safe_next(nxt: str) -> str:
    # only allow local paths, never another site
    return nxt if nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt else ""


def _login_response(user: dict, nxt: str = "") -> RedirectResponse:
    resp = RedirectResponse(_safe_next(nxt) or HOME_BY_ROLE.get(user["role"], "/"), status_code=303)
    resp.set_cookie(COOKIE, make_token(user["id"], user["role"]), httponly=True, samesite="lax", secure=(get_settings().production_mode or get_settings().secure_cookies))
    return resp


@router.get("/login")
def login_page(request: Request, next: str = ""):
    return render(request, "login.html", {"next": next})


@router.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...), next: str = Form("")):
    if not login_allowed(email, request.client.host if request.client else "unknown"):
        return render(request, "login.html", {"error": "Too many attempts. Try again later.", "next": next}, 429)
    user = service.authenticate(email, password)
    if not user:
        return render(request, "login.html", {"error": "Wrong email or password.", "next": next}, 401)
    for hook in post_login_hooks:  # optional extra step, e.g. admin 2FA add-on
        try:
            url = hook(user)
        except Exception:
            url = None
        if url:
            resp = RedirectResponse(url, status_code=303)
            resp.set_cookie(COOKIE, make_token(user["id"], user["role"], {"pending": True}),
                            httponly=True, samesite="lax", secure=(get_settings().production_mode or get_settings().secure_cookies))
            return resp
    return _login_response(user, next)


@router.get("/logout")
def logout():
    resp = RedirectResponse("/", status_code=303)
    resp.delete_cookie(COOKIE)
    return resp


@router.get("/register")
def register_page(request: Request):
    return render(request, "register.html")


@router.post("/register")
def register(request: Request, name: str = Form(...), email: str = Form(...),
             password: str = Form(...)):
    # Only donors can sign themselves up; staff accounts are created by the NGO.
    try:
        user = service.create_user(name, email, password, "donor")
    except ValueError as e:
        return render(request, "register.html", {"error": str(e)}, 400)
    return _login_response(user)
