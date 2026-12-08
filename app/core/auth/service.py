from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

from app.core.auth.security import ROLES, hash_password, verify_password
from app.db import get_db

DEMO_USERS = [
    ("Asha Admin", "admin@demo.org", "admin"),
    ("Ravi Admin", "admin2@demo.org", "admin"),
    ("Kiran Coordinator", "coord@demo.org", "coordinator"),
    ("Divya Donor", "donor@demo.org", "donor"),
]
DEMO_PASSWORD = "demo1234"


def create_user(name: str, email: str, password: str, role: str) -> dict:
    if role not in ROLES:
        raise ValueError("Unknown role")
    email = email.strip().lower()
    if len(password) < 6:
        raise ValueError("Password must be at least 6 characters")
    doc = {
        "name": name.strip(),
        "email": email,
        "role": role,
        "password_hash": hash_password(password),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        res = get_db().users.insert_one(doc)
    except DuplicateKeyError:
        raise ValueError("An account with this email already exists")
    doc["_id"] = res.inserted_id
    doc["id"] = str(res.inserted_id)
    return doc


def authenticate(email: str, password: str) -> dict | None:
    user = get_db().users.find_one({"email": email.strip().lower()})
    if user and verify_password(password, user["password_hash"]):
        user["id"] = str(user["_id"])
        return user
    return None


def seed_demo_users() -> int:
    made = 0
    for name, email, role in DEMO_USERS:
        if not get_db().users.find_one({"email": email}):
            create_user(name, email, DEMO_PASSWORD, role)
            made += 1
    return made
