"""Demo data for the hackathon (Stage 8). Runs only when DEMO_DATA=true and there are no needs yet.

Everything goes through the real services, so every step is on the ledger, events fire,
add-ons react (red flags, alerts, signatures) and Verify stays green.
  TL-0001  closed, clean (family's phone code)          TL-0006  funding, ₹2,000 of ₹6,000 raised
  TL-0002  closed, confirmed by a village witness        TL-0007  approved, no donations yet
  TL-0003  proof submitted, all green (one-click close)  TL-0008  pending, DUPLICATE beneficiary (fraud)
  TL-0004  proof submitted, photo 18 km away (fraud)     TL-0009  pending, clean (approve it live)
  TL-0005  items bought, waiting for delivery (placed at DEMO_SITE_LAT/LNG, the venue)
"""
import io
import logging
import re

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
    ("Monthly ration for a widow's family", "Lakshmamma", "9845012345", "Kadur", 13.5527, 76.0119,
     [("Rice 25 kg", 1, 1200), ("Dal 5 kg", 1, 650), ("Cooking oil 5 L", 1, 750)]),
    ("Wheelchair for a disabled farmer", "Siddappa Gowda", "9900112233", "Malur", 13.0037, 77.9381,
     [("Wheelchair", 1, 6500)]),
    ("Sewing machine for self-employment", "Fathima Begum", "9741203344", "Hoskote", 13.0707, 77.7982,
     [("Sewing machine", 1, 7800), ("Thread and needles kit", 1, 400)]),
    ("Medicines for a TB patient (3 months)", "Manjunath S", "9632145870", "Chikkaballapur", 13.4355, 77.7315,
     [("Medicine course", 3, 1100)]),
    ("Solar lamp and study table for 3 students", "Gangamma", "9480011223", "Doddaballapur", 13.2957, 77.5364,
     [("Solar lamp", 3, 1200), ("Study table", 1, 2400)]),
    ("Blankets for an old-age home", "Sneha Old Age Home", "9019988776", "Ramanagara", 12.7209, 77.2799,
     [("Blanket", 20, 350)]),
    ("School kit for Ramesh's children (again)", "Ramesh Kumaar", "9876543221", "Hosahalli", 13.0480, 77.5110,
     [("School bag", 2, 450), ("Notebook set", 2, 300)]),
    ("Hearing aid for a child", "Kavya R", "9988776655", "Tumkur", 13.3409, 77.1010,
     [("Hearing aid", 1, 4500)]),
]


def _photo(lat, lng, seed):
    from PIL import Image

    img = Image.effect_noise((96, 96), 60 + seed).convert("RGB")
    img = img.resize((480, 480))
    exif = Image.Exif()

    def dms(v):
        v = abs(v); d = int(v); m = int((v - d) * 60); s = round(((v - d) * 60 - m) * 60, 2)
        return (d, m, s)
    exif[0x8825] = {1: "N", 2: dms(lat), 3: "E", 4: dms(lng)}
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def _invoice(seed):
    from PIL import Image, ImageDraw

    img = Image.new("RGB", (400, 520), "white")
    d = ImageDraw.Draw(img)
    d.text((20, 20), f"TAX INVOICE  #{seed}", fill="black")
    for i in range(12):
        d.line((20, 70 + i * 35, 380, 70 + i * 35), fill=(seed * 13 % 200, 0, 0))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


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
    for wname, wphone, role, village in [("Sharada Patil", "9123456780", "ASHA worker", "Kadur"),
                                         ("Basavaraj H", "9123456781", "Panchayat member", "Hosahalli"),
                                         ("Shobha K", "9123456782", "Teacher", "Malur")]:
        witnesses.add(wname, wphone, role, village, admin)

    from app.config import get_settings
    st = get_settings()
    needs = list(NEEDS)
    t, b, ph, _v, _la, _ln, it = needs[4]  # TL-0005 is delivered live on stage: put it at the venue
    needs[4] = (t, b, ph, "Uttarahalli", st.demo_site_lat, st.demo_site_lng, it)
    made = []
    for title, ben, phone, village, lat, lng, items in needs:
        need = NeedIn(title=title, description="Verified by the field coordinator during a home visit.",
                      beneficiary={"name": ben, "phone": phone, "village": village},
                      items=[{"name": n, "qty": q, "unit_cost": c} for n, q, c in items], lat=lat, lng=lng)
        made.append(cases.create(need, coord))
    c = {i + 1: x for i, x in enumerate(made)}

    for i in range(1, 8):
        cases.approve(c[i]["id"], c[i]["estimate"], admin)

    plan = {1: [(divya, 1000), (arjun, c[1]["estimate"] - 1000)],
            2: [(meera, c[2]["estimate"])],
            3: [(divya, 3000), (meera, c[3]["estimate"] - 3000)],
            4: [(arjun, c[4]["estimate"])],
            5: [(divya, c[5]["estimate"])],
            6: [(meera, 1200), (divya, 800)]}
    for i, pays in plan.items():
        for donor, amt in pays:
            _pay(c[i]["code"], donor, amt)

    vendors = {1: "Sri Ganesh Stationers", 2: "Kadur Provision Store", 3: "Malur Medicals & Aids",
               4: "Hoskote Sewing Centre", 5: "Jan Aushadhi Kendra"}
    for i, vendor in vendors.items():
        # TL-0001 and TL-0003 came in under plan, so the "money saved" panels have something to show
        bill = c[i]["estimate"] - {1: 300, 3: 450}.get(i, 0)
        inv.record_purchase(c[i]["code"], vendor, f"INV-{2400 + i}", bill,
                            [{"name": n, "qty": q} for n, q, _ in needs[i - 1][6]], (_invoice(i), f"invoice{i}.png"), admin2)

    # deliveries
    for i in (1, 2, 3):
        x = cases.get(c[i]["code"])
        proofs.upload_photo(x["code"], _photo(x["lat"] + 0.002, x["lng"] + 0.001, i), f"d{i}.jpg", coord)
    _confirm(c[1]["code"], coord)
    w = witnesses.for_village("Kadur")[0]
    _confirm(c[2]["code"], coord, "witness", str(w["_id"]))
    _confirm(c[3]["code"], coord)
    x = cases.get(c[4]["code"])
    proofs.upload_photo(x["code"], _photo(x["lat"] + 0.16, x["lng"], 4), "d4.jpg", coord)  # ~18 km north
    _confirm(c[4]["code"], coord)

    proofs.close(c[1]["code"], admin)
    proofs.close(c[2]["code"], admin)

    from app.features import is_on
    if is_on("thanks"):
        db.thanks.insert_one({"case_code": c[1]["code"], "message": "Thank you. My children went to school with new bags today.",
                              "consent": True, "by": coord["id"], "at": cases.now()})
    if is_on("concerns"):
        from app.core.ledger import service as ledger
        db.concerns.insert_one({"case_code": c[6]["code"], "text": "Are the solar lamps bought locally or online? Local shops may be cheaper.",
                                "by_name": "A villager", "by_user": None, "status": "open", "at": cases.now()})
        ledger.append("concern.raised", case_code=c[6]["code"], extra={"text": "Are the solar lamps bought locally or online?"},
                      actor="public")
    # One General Fund gift ("wherever it is needed most") waiting for an admin to share it out.
    o = donations.create_general_order(3000, arjun, force_gateway="demo")
    pid = "pay_demo_seed" + o["contribution_id"][-6:]
    donations.confirm_payment(o["order_id"], pid, donations.demo_sign(o["order_id"], pid), arjun)
    log.info("Demo data loaded: %d needs", len(made))
    return True
