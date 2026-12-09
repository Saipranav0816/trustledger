"""My Impact (I2): a donor's own impact page + a shareable PNG card with a QR code."""
import io
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from app.core.auth.security import require_role
from app.core.web import render, rupees
from app.db import get_db

router = APIRouter()
MILESTONES = [(1, "First donation"), (500, "₹500 given"), (2000, "₹2,000 given"), (5000, "₹5,000 given"),
              (10000, "₹10,000 given")]


def impact(user_id: str) -> dict:
    db = get_db()
    allp = list(db.donations.find({"donor_id": user_id, "status": "paid"}))
    gifts_ = [d for d in allp if d.get("kind") != "share"]           # what the donor gave
    dons = [d for d in allp if d.get("kind") != "general"]           # money sitting on needs
    codes = sorted({d["case_code"] for d in dons})
    cases = {c["code"]: c for c in db.cases.find({"code": {"$in": codes}})}
    given = sum(d["amount"] for d in gifts_)
    verified = sum(d["amount"] for d in dons if cases.get(d["case_code"], {}).get("state") == "CLOSED")
    closed = [c for c in cases.values() if c["state"] == "CLOSED"]
    villages = sorted({c["beneficiary"]["village"] for c in cases.values()})
    pins = [{"code": c["code"], "title": c["title"], "village": c["beneficiary"]["village"],
             "lat": round(c["lat"], 2), "lng": round(c["lng"], 2), "state": c["state"]} for c in cases.values()]
    reached = [label for amt, label in MILESTONES if given >= amt]
    if closed:
        reached.append(f"{len(closed)} need{'' if len(closed) == 1 else 's'} delivered and verified")
    return {"given": given, "verified": verified, "needs": len(codes), "families": len(closed),
            "villages": villages, "pins": pins, "milestones": reached, "donations": len(gifts_)}


@router.get("/my-impact")
def page(request: Request, user=Depends(require_role("donor"))):
    return render(request, "myimpact.html", {"im": impact(user["id"])})


@router.get("/my-impact/card.png")
def card(request: Request, user=Depends(require_role("donor"))):
    from PIL import Image, ImageDraw, ImageFont
    import qrcode

    im = impact(user["id"])
    W, H = 1080, 1080
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)

    def font(size):
        for f in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "Arial Bold.ttf"):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                continue
        return ImageFont.load_default()

    d.rectangle([0, 0, W, 140], fill="black")
    d.text((60, 40), "TRUSTLEDGER · MY IMPACT", fill="white", font=font(52))
    y = 200
    for big, small in [(rupees(im["given"]).replace("₹", "Rs "), "given, every rupee locked to a need"),
                       (rupees(im["verified"]).replace("₹", "Rs "), "proven delivered with photo + confirmation"),
                       (str(im["families"]), "families helped (verified & closed)"),
                       (str(len(im["villages"])), "villages reached")]:
        d.text((60, y), big, fill="black", font=font(96))
        d.text((60, y + 105), small, fill="black", font=font(34))
        y += 190
    base = str(request.base_url).rstrip("/")
    q = qrcode.make(base + "/dashboard", box_size=7, border=2).convert("RGB").resize((260, 260))
    img.paste(q, (W - 320, H - 330))
    d.text((60, H - 90), "Scan to verify the public ledger", fill="black", font=font(34))
    d.rectangle([0, 0, W - 1, H - 1], outline="black", width=8)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png",
                    headers={"Content-Disposition": 'inline; filename="my-impact.png"'})


def register(app):
    from app.core.web import add_template_dir, register_nav

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_nav("My impact", "/my-impact", ("donor",))
