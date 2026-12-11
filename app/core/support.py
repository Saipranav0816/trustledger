"""Read-only public information and private, rate-limited support inbox."""
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import re

from fastapi import APIRouter, Depends, Form, Request
from app.config import get_settings
from app.core.auth.security import require_role
from app.core.web import go, render
from app.db import get_db

router = APIRouter()
SUBJECTS = ("General question", "Partnership", "Donation support", "Report an issue")
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,40}$")


@router.get("/about")
def about(request: Request):
    return render(request, "public-info.html", {"section": "about"})


@router.get("/how-it-works")
def how_it_works(request: Request):
    return render(request, "public-info.html", {"section": "how"})


@router.get("/faq")
def faq(request: Request):
    return render(request, "public-info.html", {"section": "faq"})


@router.get("/contact")
def contact(request: Request, sent: int = 0):
    return render(request, "contact.html", {"sent": sent == 1, "subjects": SUBJECTS})


@router.post("/contact")
def submit_contact(request: Request, name: str = Form(...), email: str = Form(...),
                   subject: str = Form(...), message: str = Form(...), website: str = Form("")):
    # Hidden honeypot: do not store or publicly confirm a spam request.
    if website:
        return go("/contact", msg="Request received.")
    name, email, message = name.strip(), email.strip().lower(), message.strip()
    values = {"name": name, "email": email, "subject": subject, "message": message}
    if not (1 <= len(name) <= 80 and EMAIL.fullmatch(email) and subject in SUBJECTS and 10 <= len(message) <= 2000):
        return render(request, "contact.html", {"subjects": SUBJECTS, "error": "Please check all fields. Message must contain 10–2000 characters.", "values": values}, 422)
    now = datetime.now(timezone.utc)
    ip = request.client.host if request.client else "unknown"
    secret = get_settings().jwt_secret.encode()
    bucket = now.strftime("%Y-%m-%d-%H")
    key = hmac.new(secret, (ip + "|" + email + "|" + bucket).encode(), sha256).hexdigest()
    db = get_db()
    if db.support_messages.count_documents({"rate_key": key}) >= 4:
        return render(request, "contact.html", {"subjects": SUBJECTS, "error": "Too many messages. Please try again later.", "values": values}, 429)
    db.support_messages.insert_one({
        "name": name, "email": email, "subject": subject, "message": message,
        "created_at": now.isoformat(), "rate_key": key, "status": "new"
    })
    return go("/contact?sent=1")


@router.get("/admin/support")
def admin_support(request: Request, user=Depends(require_role("admin"))):
    rows = list(get_db().support_messages.find({}, {"rate_key": 0}).sort("created_at", -1).limit(80))
    return render(request, "support-inbox.html", {"rows": rows})
