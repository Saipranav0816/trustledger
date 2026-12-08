"""Passwords (bcrypt), JWT in an HttpOnly cookie, and role checks (RBAC)."""
from datetime import datetime, timedelta, timezone

import bcrypt
from bson import ObjectId
from fastapi import HTTPException, Request
from jose import JWTError, jwt

from app.config import get_settings
from app.db import get_db

COOKIE = "tl_token"
ROLES = ("donor", "coordinator", "admin")

# Optional extra login steps (used by the twofa add-on). Each hook gets the user
# dict and returns a URL to redirect to, or None to finish login normally.
post_login_hooks: list = []


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def make_token(user_id: str, role: str, extra: dict | None = None) -> str:
    s = get_settings()
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=s.jwt_minutes),
        **(extra or {}),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def read_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except JWTError:
        return None


def user_from_request(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    data = read_token(token)
    if not data or data.get("pending"):
        return None
    try:
        user = get_db().users.find_one({"_id": ObjectId(data["sub"])})
    except Exception:
        return None
    if user:
        user["id"] = str(user["_id"])
    return user


class LoginRequired(Exception):
    pass


def current_user(request: Request) -> dict:
    user = getattr(request.state, "user", None)
    if not user:
        raise LoginRequired()
    return user


def require_role(*roles: str):
    def dep(request: Request) -> dict:
        user = current_user(request)
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="Your role cannot open this page.")
        return user

    return dep
