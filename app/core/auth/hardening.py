"""Bounded login throttling and strict same-origin browser request protection."""
import hashlib
import time
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit

from app.config import get_settings
from app.db import get_db

def origin_of(value):
    try:
        u = urlsplit(value)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
            return None
        return (u.scheme, u.hostname.lower(), u.port or (443 if u.scheme == "https" else 80))
    except (ValueError, TypeError):
        return None

def same_origin(headers, base_url):
    expected = origin_of(base_url)
    supplied = headers.get("origin") or headers.get("referer")
    return bool(expected and supplied and origin_of(supplied) == expected)

def login_allowed(email, ip):
    s = get_settings()
    if not s.production_mode:
        return True
    db = get_db()
    bucket = int(time.time() // 300)
    from pymongo import ReturnDocument
    for kind, value, limit in (("account", email.strip().lower(), s.login_attempt_limit),
                                ("ip", ip, max(100, s.login_attempt_limit * 10))):
        key = hashlib.sha256(f"{kind}|{value}|{bucket}".encode()).hexdigest()
        row = db.login_limits.find_one_and_update(
            {"_id": key}, {"$inc": {"count": 1}, "$setOnInsert": {
                "expires": datetime.now(timezone.utc) + timedelta(minutes=10)}},
            upsert=True, return_document=ReturnDocument.AFTER)
        if row["count"] > limit:
            return False
    return True
