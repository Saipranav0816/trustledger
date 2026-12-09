import logging
import smtplib
import threading
from datetime import datetime, timezone
from email.message import EmailMessage

from app import events
from app.config import get_settings
from app.db import get_db

log = logging.getLogger("trustledger.notify")

STEPS = {
    "donation.paid": ("Donated", "Thank you! Your ₹{amount} is locked to {code} and can only be spent on it."),
    "purchase.recorded": ("Bought", "Items for {code} were bought from {vendor} (invoice {invoice_no}, ₹{amount})."),
    "proof.otp_verified": ("Delivered", "Delivery of {code} was confirmed {how}."),
    "case.closed": ("Closed", "{code} is verified and closed. Every rupee is accounted for on the public ledger."),
    "fund.leftover_moved": ("Leftover", "{code} closed ₹{amount} under budget. That ₹{amount} moved to the General Fund, where it will be locked to the next approved need."),
    "case.sent_back": ("Rechecking", "An admin sent the proof for {code} back for correction. We'll tell you when it's fixed."),
}


def subscribe():
    for ev in STEPS:
        events.on(ev)(lambda d, ev=ev: notify(ev, d))


def _ledger_seq(code: str, event: str):
    e = get_db().ledger.find_one({"case_code": code, "event": event}, sort=[("seq", -1)])
    return e["seq"] if e else None


def notify(event: str, d: dict):
    db = get_db()
    step, template = STEPS[event]
    if event == "donation.paid":
        donors = {d["donor_id"]}
    else:
        donors = set(db.donations.distinct("donor_id", {"case_id": d["case_id"], "status": "paid"}))
    donors = {x for x in donors if len(str(x)) == 24}  # real users only (skip the NGO's own leftover gifts)
    if not donors:
        return
    how = {"beneficiary": "by the family with their own one-time code",
           "witness": "by a trusted village witness with a one-time code",
           "paper": "on a signed paper slip; an admin will check by call or visit"}.get(d.get("method"), "")
    if event == "donation.paid" and d.get("from_fund"):
        template = "The NGO locked ₹{amount} of your General Fund gift {from_fund} to {code}. It can only be spent on that need."
    msg = template.format(**{"amount": "", "vendor": "", "invoice_no": "", "how": how, **d})
    seq = _ledger_seq(d["code"], event)
    now = datetime.now(timezone.utc).isoformat()
    for uid in donors:
        db.notifications.insert_one({"user_id": uid, "case_code": d["code"], "step": step, "message": msg,
                                     "ledger_seq": seq, "read": False, "emailed": False, "at": now})
    s = get_settings()
    if s.smtp_user and s.smtp_app_password:
        from bson import ObjectId
        emails = [u["email"] for u in db.users.find({"_id": {"$in": [ObjectId(x) for x in donors]}})]
        threading.Thread(target=_send_emails, args=(emails, step, d["code"], msg, seq), daemon=True).start()


def _send_emails(emails, step, code, msg, seq):
    s = get_settings()
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
            smtp.login(s.smtp_user, s.smtp_app_password)
            for to in emails:
                m = EmailMessage()
                m["Subject"] = f"TrustLedger · {code}: {step}"
                m["From"] = s.smtp_user
                m["To"] = to
                m.set_content(f"{msg}\n\nLedger proof: {s.base_url}/case/{code}"
                              f"{f' (entry #{seq})' if seq else ''}\nVerify the whole ledger: {s.base_url}/ledger?verify=1\n")
                smtp.send_message(m)
        get_db().notifications.update_many({"case_code": code, "step": step}, {"$set": {"emailed": True}})
    except Exception:
        log.exception("email failed")
