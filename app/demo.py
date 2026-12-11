"""Demo data for the hackathon. Runs only when DEMO_DATA=true and there are no needs yet.
Only the needs the 5-minute demo uses (docs/05_DEMO_SCRIPT.md), trimmed on 9 Dec at the team's request.

Everything goes through the real services, so every step is on the ledger, events fire,
add-ons react (red flags, alerts, signatures) and Verify stays green.
  TL-0001  closed, clean: full rupee trail + map, thank-you note, ₹300 saved, leftover -> General Fund
  TL-0002  proof submitted, all green (one-click "Verify & close"), bought ₹450 under plan
  TL-0003  proof submitted, delivery photo ~18 km away (planted fraud: closing is blocked)
  TL-0004  items bought, waiting for delivery; placed at DEMO_SITE_LAT/LNG (delivered live on stage)
  TL-0005  open, ₹2,000 of ₹6,000 raised: Live Wall / General Fund target, has a public question
  TL-0006  pending, same beneficiary phone as TL-0001 (planted duplicate)
Plus a ₹3,000 General Fund gift from Arjun, and three village witnesses.
"""
import datetime as _dt
import io
import logging
import re
import sys
from contextlib import contextmanager

from app.core.auth.service import create_user
from app.core.cases import service as cases
from app.core.cases.models import NeedIn
from app.core.donations import service as donations
from app.core.inventory import service as inv
from app.core.proofs import service as proofs
from app.core.witnesses import service as witnesses
from app.db import get_db

log = logging.getLogger("trustledger.demo")

EXTRA_DONORS = [("Arjun Rao", "arjun@demo.org"), ("Meera Iyer", "meera@demo.org")]

NEEDS = [
    # title, beneficiary, phone, village, lat, lng, items
    ("School kit for 2 children", "Ramesh Kumar", "9876543221", "Hosahalli", 13.0475, 77.5101,
     [("School bag", 2, 450), ("Notebook set", 2, 300), ("Uniform", 2, 500)]),
    ("Wheelchair for a disabled farmer", "Siddappa Gowda", "9900112233", "Malur", 13.0037, 77.9381,
     [("Wheelchair", 1, 6500)]),
    ("Sewing machine for self-employment", "Fathima Begum", "9741203344", "Hoskote", 13.0707, 77.7982,
     [("Sewing machine", 1, 7800), ("Thread and needles kit", 1, 400)]),
    ("Medicines for a TB patient (3 months)", "Manjunath S", "9632145870", "Chikkaballapur", 13.4355, 77.7315,
     [("Medicine course", 3, 1100)]),
    ("Solar lamp and study table for 3 students", "Gangamma", "9480011223", "Doddaballapur", 13.2957, 77.5364,
     [("Solar lamp", 3, 1200), ("Study table", 1, 2400)]),
    ("School kit for Ramesh's children (again)", "Ramesh Kumaar", "9876543221", "Hosahalli", 13.0480, 77.5110,
     [("School bag", 2, 450), ("Notebook set", 2, 300)]),
]


def _photo(lat, lng, seed):
    """A simple drawn 'delivery photo' (a home, a person and the delivered items) with EXIF GPS.
    Each seed changes the layout and colours, so photo-reuse detection does not match them."""
    import random

    from PIL import Image, ImageDraw, ImageFilter

    rnd = random.Random(seed * 7919)
    W, H = 640, 480
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    sky = [(255, 214, 165), (190, 222, 245), (250, 235, 205)][seed % 3]
    for y in range(H):  # sky gradient, then the ground
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(c * (1 - .25 * t)) for c in sky))
    hy = rnd.randint(250, 310)
    d.polygon([(0, hy), (W, hy - rnd.randint(-40, 40)), (W, H), (0, H)], fill=(196, 142, 96) if seed % 2 else (150, 160, 90))
    hx = rnd.randint(30, 300)  # the home
    wall = [(245, 232, 210), (230, 200, 160), (220, 225, 230)][seed % 3]
    d.rectangle([hx, hy - 120, hx + 220, hy + 40], fill=wall, outline=(110, 60, 30), width=4)
    d.polygon([(hx - 20, hy - 120), (hx + 110, hy - 200), (hx + 240, hy - 120)], fill=(184, 74, 26))
    d.rectangle([hx + 90, hy - 50, hx + 135, hy + 40], fill=(120, 70, 40))
    d.rectangle([hx + 25, hy - 90, hx + 65, hy - 55], fill=(244, 162, 58))
    px = hx + 260 if hx < 300 else hx - 120  # a person and the delivered boxes
    d.ellipse([px, hy - 130, px + 40, hy - 90], fill=(140, 90, 60))
    d.rectangle([px + 5, hy - 90, px + 35, hy - 10], fill=[(46, 125, 80), (184, 74, 26), (60, 90, 160)][seed % 3])
    for i in range(rnd.randint(2, 4)):
        bx = px + 50 + i * 46
        d.rectangle([bx, hy - 30 - (i % 2) * 20, bx + 42, hy + 10], fill=(210, 170, 110), outline=(120, 80, 40), width=3)
    if seed % 2 == 0:  # a tree on some photos
        tx = rnd.randint(500, 600)
        d.rectangle([tx, hy - 80, tx + 12, hy + 10], fill=(110, 70, 40))
        d.ellipse([tx - 40, hy - 160, tx + 52, hy - 60], fill=(80, 130, 70))
    img = img.filter(ImageFilter.SMOOTH)
    exif = Image.Exif()

    def dms(v):
        v = abs(v); d_ = int(v); m = int((v - d_) * 60); s_ = round(((v - d_) * 60 - m) * 60, 2)
        return (d_, m, s_)
    exif[0x8825] = {1: "N", 2: dms(lat), 3: "E", 4: dms(lng)}
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85, exif=exif)
    return buf.getvalue()


def _invoice(seed, vendor="Local shop", items=(), total=0, when=""):
    """A plain shop bill: shop name, bill number, items, total. Drawn, not a real bill."""
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (420, 560), (252, 250, 244))
    d = ImageDraw.Draw(img)
    d.text((20, 18), vendor.upper(), fill=(30, 30, 30))
    d.text((20, 36), "Cash / UPI bill  (demo illustration)", fill=(90, 90, 90))
    d.text((20, 58), f"Bill no. INV-{2400 + seed}    {when}", fill=(30, 30, 30))
    d.line((20, 80, 400, 80), fill=(60, 60, 60), width=2)
    y = 92
    for name, qty in items:
        d.text((20, y), f"{name}", fill=(30, 30, 30)); d.text((300, y), f"x {qty}", fill=(30, 30, 30)); y += 24
    d.line((20, y + 6, 400, y + 6), fill=(60, 60, 60), width=1)
    d.text((20, y + 16), "TOTAL", fill=(30, 30, 30)); d.text((300, y + 16), f"Rs {total:,}", fill=(30, 30, 30))
    d.text((20, 520), "Thank you. Visit again.", fill=(120, 120, 120))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


class _Clock:
    base = None
    tick = 0


@contextmanager
def _at(days_ago: float, hour_ist: int = 11):
    """Run the block as if it happened `days_ago` days ago at `hour_ist` (IST), so the demo
    history looks like real weeks of work. Only used while seeding a fresh database: every
    app module's `datetime` is swapped for one whose now() returns that moment (+1 ms per call)."""
    real = _dt.datetime
    ist = _dt.timezone(_dt.timedelta(hours=5, minutes=30))
    day = real.now(ist) - _dt.timedelta(days=days_ago)
    _Clock.base = day.replace(hour=hour_ist, minute=(17 * hour_ist + int(days_ago * 7)) % 60, second=0,
                              microsecond=0).astimezone(_dt.timezone.utc)
    _Clock.tick = 0

    class _Then(real):
        @classmethod
        def now(cls, tz=None):
            _Clock.tick += 1
            t = _Clock.base + _dt.timedelta(milliseconds=37 * _Clock.tick)
            return t.astimezone(tz) if tz else t.replace(tzinfo=None)

    swapped = [m for m in list(sys.modules.values())
               if getattr(m, "__name__", "").startswith("app") and getattr(m, "datetime", None) is real]
    for m in swapped:
        m.datetime = _Then
    try:
        yield
    finally:
        for m in swapped:
            m.datetime = real


def _user(email):
    u = get_db().users.find_one({"email": email})
    u["id"] = str(u["_id"])
    return u


def _pay(case_code, donor, amount):
    o = donations.create_order(case_code, amount, donor, force_gateway="demo")
    pid = "pay_demo_seed" + o["contribution_id"][-6:]
    donations.confirm_payment(o["order_id"], pid, donations.demo_sign(o["order_id"], pid), donor)


def _confirm(code, user, method="beneficiary", witness_id=None):
    proofs.send_otp(code, user, method, witness_id)
    sms = get_db().sms_inbox.find_one({"case_code": code}, sort=[("at", -1)])
    proofs.verify_otp(code, re.search(r"code (\d{6})", sms["text"]).group(1), user)


def seed_demo() -> bool:
    db = get_db()
    if db.cases.count_documents({}):
        return False
    for name, email in EXTRA_DONORS:
        if not db.users.find_one({"email": email}):
            create_user(name, email, "demo1234", "donor")
    coord, admin, admin2 = _user("coord@demo.org"), _user("admin@demo.org"), _user("admin2@demo.org")
    divya, arjun, meera = _user("donor@demo.org"), _user("arjun@demo.org"), _user("meera@demo.org")
    with _at(25, 11):
      for wname, wphone, role, village in [("Sharada Patil", "9123456780", "ASHA worker", "Uttarahalli"),
                                         ("Basavaraj H", "9123456781", "Panchayat member", "Hosahalli"),
                                         ("Shobha K", "9123456782", "Teacher", "Malur")]:
          witnesses.add(wname, wphone, role, village, admin)

    from app.config import get_settings
    st = get_settings()
    needs = list(NEEDS)
    t, b, ph, _v, _la, _ln, it = needs[3]  # TL-0004 is delivered live on stage: put it at the venue
    needs[3] = (t, b, ph, "Uttarahalli", st.demo_site_lat, st.demo_site_lng, it)
    c: dict = {}

    def post(i, days, hour):
        title, ben, phone, village, lat, lng, items = needs[i - 1]
        with _at(days, hour):
            c[i] = cases.create(NeedIn(title=title, description="Verified by the field coordinator during a home visit.",
                                       beneficiary={"name": ben, "phone": phone, "village": village},
                                       items=[{"name": n, "qty": q, "unit_cost": u} for n, q, u in items], lat=lat, lng=lng), coord)

    def approve(i, days, hour):
        with _at(days, hour):
            cases.approve(c[i]["id"], c[i]["estimate"], admin)

    def pay(i, donor, amt, days, hour):
        with _at(days, hour):
            _pay(c[i]["code"], donor, amt)

    vendors = {1: "Sri Ganesh Stationers", 2: "Malur Medicals & Aids", 3: "Hoskote Sewing Centre", 4: "Jan Aushadhi Kendra"}

    def buy(i, days, hour, under=0):
        # TL-0001 and TL-0002 came in under plan, so the "money saved" panels have something to show
        bill = c[i]["estimate"] - under
        items = [(n, q) for n, q, _ in needs[i - 1][6]]
        with _at(days, hour):
            inv.record_purchase(c[i]["code"], vendors[i], f"INV-{2400 + i}", bill, [{"name": n, "qty": q} for n, q in items],
                                (_invoice(i, vendors[i], items, bill, f"{days} days ago"), f"invoice{i}.png"), admin)

    def deliver(i, days, hour, far=False):
        x = cases.get(c[i]["code"])
        with _at(days, hour):
            lat = x["lat"] + (0.16 if far else 0.002)  # far = ~18 km north (planted fraud)
            proofs.upload_photo(x["code"], _photo(lat, x["lng"] + (0 if far else 0.001), i), f"d{i}.jpg", coord)
            _confirm(x["code"], coord)

    # A realistic three weeks, oldest first, so the record book reads in order.
    post(1, 20, 10); approve(1, 19, 11)
    pay(1, divya, 1000, 19, 18); pay(1, arjun, c[1]["estimate"] - 1000, 18, 9)
    post(2, 16, 12); approve(2, 15, 10)
    buy(1, 15, 16, under=300)
    pay(2, divya, 3000, 14, 20); pay(2, meera, c[2]["estimate"] - 3000, 13, 13)
    deliver(1, 12, 11)
    with _at(11, 10):
        proofs.close(c[1]["code"], admin)
        from app.features import is_on
        if is_on("thanks"):
            db.thanks.insert_one({"case_code": c[1]["code"], "message": "Thank you. My children went to school with new bags today.",
                                  "consent": True, "by": coord["id"], "at": cases.now()})
    post(3, 11, 15); approve(3, 10, 11); pay(3, arjun, c[3]["estimate"], 9, 19)
    buy(2, 9, 12, under=450)
    post(4, 8, 10); approve(4, 7, 12)
    buy(3, 6, 15)
    pay(4, divya, c[4]["estimate"], 6, 21)
    deliver(2, 5, 11)
    post(5, 5, 16); approve(5, 4, 10)
    pay(5, meera, 1200, 4, 19)
    deliver(3, 3, 12, far=True)
    buy(4, 2, 11)
    pay(5, divya, 800, 2, 20)
    with _at(2, 22):  # one General Fund gift ("wherever it is needed most") waiting to be shared
        o = donations.create_general_order(3000, arjun, force_gateway="demo")
        pid = "pay_demo_seed" + o["contribution_id"][-6:]
        donations.confirm_payment(o["order_id"], pid, donations.demo_sign(o["order_id"], pid), arjun)
    with _at(1, 9):
        from app.features import is_on
        if is_on("concerns"):
            from app.core.ledger import service as ledger
            db.concerns.insert_one({"case_code": c[5]["code"], "text": "Are the solar lamps bought locally or online? Local shops may be cheaper.",
                                    "by_name": "A villager", "by_user": None, "status": "open", "at": cases.now()})
            ledger.append("concern.raised", case_code=c[5]["code"], extra={"text": "Are the solar lamps bought locally or online?"},
                          actor="public")
    from app.features import is_on as _on
    if _on("reviews"):
        from app.features import reviews
        for who, days, rating, text, place in [
            (divya, 4, 5, "I gave for a school kit and two weeks later I could see the shop bill and a photo from the village. First time I have actually seen where my money went.", "Bengaluru"),
            (meera, 3, 5, "The solar lamp need showed exactly what each item cost. I liked that the money stays locked to that family until the proof is checked.", "Mysuru"),
            (arjun, 1, 4, "I chose 'give where it's needed most' and got a message when my money was shared to a need. Would love more photos, but the record is very clear.", "Bengaluru")]:
            with _at(days, 20):
                reviews.add_or_update(who, rating, text, place)
    post(6, 1, 14)  # same family phone as TL-0001: the planted duplicate
    made = list(c.values())
    log.info("Demo data loaded: %d needs", len(made))
    return True
