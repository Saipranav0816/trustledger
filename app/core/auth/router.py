from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from app.core.auth import service
from app.core.auth.security import COOKIE, make_token, post_login_hooks
from app.core.web import render

router = APIRouter()

HOME_BY_ROLE = {"admin": "/admin", "coordinator": "/coordinator", "donor": "/needs"}


def _login_response(user: dict) -> RedirectResponse:
    resp = RedirectResponse(HOME_BY_ROLE.get(user["role"], "/"), status_code=303)
    resp.set_cookie(COOKIE, make_token(user["id"], user["role"]), httponly=True, samesite="lax")
    return resp


@router.get("/login")
def login_page(request: Request, next: str = ""):
    return render(request, "login.html", {"next": next})


@router.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...)):
    user = service.authenticate(email, password)
    if not user:
        return render(request, "login.html", {"error": "Wrong email or password."}, 401)
    for hook in post_login_hooks:  # optional extra step, e.g. admin 2FA add-on
        try:
            url = hook(user)
        except Exception:
            url = None
        if url:
            resp = RedirectResponse(url, status_code=303)
            resp.set_cookie(COOKIE, make_token(user["id"], user["role"], {"pending": True}),
                            httponly=True, samesite="lax")
            return resp
    return _login_response(user)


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
