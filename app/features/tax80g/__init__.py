"""80G tax receipts + yearly donation statement export (Form 10BD layout).

* Donors save their PAN and address once (/tax/profile). Every paid donation then has a printable
  80G-style receipt at /tax/receipt/{contribution_id} (only the donor and admins can open it,
  because it shows the PAN).
* Admins download the year's statement as CSV at /admin/tax/10bd.csv?fy=2026-27.

Law note (checked 9 Dec 2026): from 1 April 2026 the Income-tax Act, 2025 applies; the 80G
deduction is now section 354 and the donee statement / donor certificate are Form No. 113 / 114
(earlier Form 10BD / 10BE). The CSV uses the familiar 10BD columns; the NGO's accountant must
check the current form before filing. Demo-gateway donations are clearly marked "not valid".
NGO details (name, PAN, 80G number) come from .env and are SAMPLE values until set.
Own collection: tax_profiles."""
import csv
import io
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import Response
from markupsafe import Markup

from app.config import get_settings
from app.core.auth.security import require_role
from app.core.web import go, render
from app.db import get_db

router = APIRouter()
IST = timezone(timedelta(hours=5, minutes=30))
PAN_RE = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")

COLUMNS = ["Sr. No.", "Pre Acknowledgement Number", "ID Code", "Unique Identification Number", "Section Code",
           "Unique Registration Number (URN)", "Date of Issuance of Unique Registration Number", "Name of donor",
           "Address of donor", "Donation Type", "Mode of receipt", "Amount of donation (Indian rupees)"]

ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
        "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _two(n):
    return ONES[n] if n < 20 else (TENS[n // 10] + (" " + ONES[n % 10] if n % 10 else ""))


def _three(n):
    return (ONES[n // 100] + " Hundred" + (" " if n % 100 else "") if n >= 100 else "") + (_two(n % 100) if n % 100 else "")


def words(n: int) -> str:
    """Indian numbering: 123456 -> One Lakh Twenty Three Thousand Four Hundred Fifty Six."""
    n = int(n)
    if n == 0:
        return "Zero"
    parts = []
    for div, name in ((10_000_000, "Crore"), (100_000, "Lakh"), (1000, "Thousand")):
        if n >= div:
            parts.append(f"{words(n // div) if div == 10_000_000 else _two(n // div)} {name}")
            n %= div
    if n:
        parts.append(_three(n))
    return " ".join(parts)


def fy_of(iso: str) -> str:
    d = datetime.fromisoformat(iso).astimezone(IST)
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start}-{str(start + 1)[2:]}"


def profile(user_id: str) -> dict | None:
    return get_db().tax_profiles.find_one({"user_id": user_id})


@router.get("/tax/profile")
def profile_page(request: Request, user=Depends(require_role("donor")), next: str = "", err: str = "", msg: str = ""):
    return render(request, "tax_profile.html", {"p": profile(user["id"]) or {}, "next": next, "error": err, "msg": msg})


@router.post("/tax/profile")
def save_profile(pan: str = Form(...), address: str = Form(...), next: str = Form(""), user=Depends(require_role("donor"))):
    pan = pan.strip().upper()
    if not PAN_RE.match(pan):
        return go("/tax/profile", err="PAN must look like ABCDE1234F.")
    address = " ".join(address.split())[:300]
    if len(address) < 10:
        return go("/tax/profile", err="Please give your full address (it is printed on the receipt).")
    get_db().tax_profiles.update_one({"user_id": user["id"]}, {"$set": {
        "user_id": user["id"], "pan": pan, "address": address, "id_code": "PAN",
        "at": datetime.now(timezone.utc).isoformat()}}, upsert=True)
    dest = next if next.startswith("/tax/receipt/") else "/my-donations"
    return go(dest, msg="PAN and address saved. Your 80G receipts are ready.")


@router.get("/tax/receipt/{cid}")
def receipt(request: Request, cid: str, user=Depends(require_role("donor", "admin"))):
    don = get_db().donations.find_one({"contribution_id": cid, "status": "paid"})
    if not don or (user["role"] == "donor" and don["donor_id"] != user["id"]):
        raise HTTPException(404, "No paid donation of yours with this Contribution ID.")
    if don.get("kind") == "share":  # the tax receipt belongs to the General Fund gift itself
        return go(f"/tax/receipt/{don['from_contribution']}")
    p = profile(don["donor_id"])
    if not p and user["role"] == "donor":
        return go(f"/tax/profile?next=/tax/receipt/{cid}", msg="Add your PAN and address once to get 80G receipts.")
    s = get_settings()
    return render(request, "tax_receipt.html", {
        "don": don, "p": p or {}, "s": s, "fy": fy_of(don["paid_at"]), "words": words(don["amount"]),
        "receipt_no": f"80G/{fy_of(don['paid_at'])}/{cid}", "demo": don.get("gateway") == "demo",
        "sample_ngo": "sample" in s.ngo_80g_reg_no.lower()})


def statement_rows(fy: str) -> tuple[list[list], dict]:
    s = get_settings()
    db = get_db()
    by_donor: dict[str, dict] = {}
    stats = {"donations": 0, "no_pan": 0, "demo": 0}
    for d in db.donations.find({"status": "paid", "kind": {"$ne": "share"}, "source": {"$ne": "leftover"}}).sort("paid_at", 1):
        if fy_of(d["paid_at"]) != fy:
            continue
        stats["donations"] += 1
        stats["demo"] += d.get("gateway") == "demo"
        kind = "Others" if d.get("kind") == "general" else "Specific grant"
        row = by_donor.setdefault((d["donor_id"], kind), {"name": d["donor_name"], "amount": 0, "kind": kind})
        row["amount"] += d["amount"]
    rows = []
    for i, ((uid, _k), r) in enumerate(by_donor.items(), 1):
        p = profile(uid) or {}
        if not p:
            stats["no_pan"] += 1
        rows.append([i, "", p.get("id_code", ""), p.get("pan", ""), s.tax_section_code, s.ngo_80g_reg_no.split(" (")[0],
                     s.ngo_80g_date, r["name"], p.get("address", ""), r["kind"],
                     "Electronic modes including account payee cheque/draft", r["amount"]])
    return rows, stats


@router.get("/admin/tax")
def admin_page(request: Request, fy: str = "", user=Depends(require_role("admin"))):
    fys = sorted({fy_of(d["paid_at"]) for d in get_db().donations.find({"status": "paid"}, {"paid_at": 1})}, reverse=True)
    fy = fy or (fys[0] if fys else fy_of(datetime.now(timezone.utc).isoformat()))
    rows, stats = statement_rows(fy)
    return render(request, "tax_admin.html", {"fy": fy, "fys": fys, "rows": rows, "stats": stats, "cols": COLUMNS,
                                              "s": get_settings()})


@router.get("/admin/tax/10bd.csv")
def export(fy: str, user=Depends(require_role("admin"))):
    if not re.fullmatch(r"\d{4}-\d{2}", fy):
        raise HTTPException(400, "fy must look like 2026-27")
    rows, _ = statement_rows(fy)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(COLUMNS)
    w.writerows(rows)
    from app.core.ledger import service as ledger
    ledger.append("tax.statement_exported", extra={"fy": fy, "donors": len(rows),
                                                   "total": sum(r[-1] for r in rows)}, actor=ledger.actor_of(user))
    return Response(buf.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="donation-statement-10BD-{fy}.csv"'})


def receipt_slot(request, don=None, **_):
    user = getattr(request.state, "user", None)
    if not don or don.get("source") == "leftover" or not user or (user["role"] == "donor" and user["id"] != don["donor_id"]) or user["role"] not in ("donor", "admin"):
        return ""
    cid = don.get("from_contribution") or don["contribution_id"]
    return Markup(f'<p class="mt-3"><a class="btn-ghost" href="/tax/receipt/{cid}">80G tax receipt</a></p>')


def my_donations_slot(request, user=None, **_):
    if not user:
        return ""
    p = profile(user["id"])
    txt = (f"80G receipts: PAN {p['pan'][:2]}•••••{p['pan'][-3:]} saved · <a class='underline' href='/tax/profile'>change</a>"
           if p else "Want 80G tax receipts? <a class='underline' href='/tax/profile'>Add your PAN and address once</a>.")
    return Markup(f'<p class="text-sm mt-4 border border-black p-2">{txt} Open any receipt and press “80G tax receipt”.</p>')



def bento_tile(request, **_):
    from markupsafe import Markup as _M
    return _M('<a class="tl-tile" href="/faq" data-reveal><span class="tl-tile-k">Tax benefit</span>'
              '<span class="tl-tile-v tl-tile-v-sm">80G receipts</span>'
              '<span class="tl-tile-s">Add your PAN once and download a tax receipt for any gift.</span></a>')

def register(app):
    from app.core.web import add_template_dir, register_nav, register_slot
    register_slot("home_bento", bento_tile)

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("Tax (80G)", "/admin/tax", ("admin",))
    register_slot("receipt", receipt_slot)
    register_slot("my_donations", my_donations_slot)
