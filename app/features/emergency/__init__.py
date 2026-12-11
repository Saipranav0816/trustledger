"""Demo emergency desk: image evidence, simulated official reference and two-admin review.
Uses existing General Fund service; no real bank payment or government verification.
"""
import hashlib
import io
from pathlib import Path
from bson.binary import Binary
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from PIL import Image
from pymongo.errors import DuplicateKeyError
from app.config import get_settings
from app.core.auth.security import require_role
from app.core.cases import service as cases
from app.core.fund import service as fund
from app.core.ledger import service as ledger
from app.core.web import go, render
from app.db import get_db

router=APIRouter()
OFFICIAL={
 "SIM-FLOOD-001":{"type":"Flood","district":"Demo district North","issuer":"Fictional relief office","severity":"Critical"},
 "SIM-FIRE-002":{"type":"Fire","district":"Demo district South","issuer":"Fictional relief office","severity":"High"},
 "SIM-LAND-003":{"type":"Landslide","district":"Demo district East","issuer":"Fictional relief office","severity":"High"},
}
def require_demo():
    s=get_settings()
    if not s.demo_tools or s.payment_mode!="demo":
        raise HTTPException(403,"Simulated emergency desk requires DEMO_TOOLS and PAYMENT_MODE=demo.")

def validate_image(data):
    if not 0<len(data)<=4*1024*1024:
        raise ValueError("Image must be between 1 byte and 4 MB")
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt=img.format
            if fmt not in ("JPEG","PNG","WEBP") or img.width*img.height>16_000_000:
                raise ValueError("Unsupported image or dimensions")
            img.verify()
        return {"JPEG":"image/jpeg","PNG":"image/png","WEBP":"image/webp"}[fmt]
    except Exception as exc:
        raise ValueError("Upload a valid JPEG, PNG or WEBP image") from exc

def alert(user,code,reference,disaster,district,families,amount,description,data):
    require_demo()
    db=get_db()
    c=cases.get(code)
    if not c or c["state"] not in cases.OPEN_FOR_DONATIONS:
        raise ValueError("Link an approved, funding-eligible relief case")
    official=OFFICIAL.get(reference)
    if not official or official["type"]!=disaster or official["district"]!=district:
        raise ValueError("Reference, disaster type and district must match the simulated official record")
    if not 1<=families<=100000 or not 1<=amount<=(c.get("cap") or 0)-c.get("raised",0):
        raise ValueError("Affected families or requested amount is outside the permitted range")
    if not 10<=len(description.strip())<=1000:
        raise ValueError("Describe the emergency in 10–1000 characters")
    mime=validate_image(data)
    digest=hashlib.sha256(data).hexdigest()
    if db.proofs.find_one({"sha256":digest}) or db.purchases.find_one({"invoice_sha256":digest}):
        raise ValueError("Image duplicates existing evidence")
    doc={"_id":c["code"],"case_code":c["code"],"reference":reference,"disaster":disaster,"district":district,
         "families":families,"requested":amount,"description":description.strip(),"image_hash":digest,
         "image":Binary(data),"mime":mime,"created_by":user["id"],"created_at":cases.now(),
         "state":"PENDING","simulated":True}
    try:
        db.emergencies.insert_one(doc)
    except DuplicateKeyError as exc:
        raise ValueError("Case already has an alert, or image was already submitted") from exc
    ledger.append("emergency.reported",col="emergencies",ref_id=c["code"],case_code=c["code"],
                  facts={"image_hash":digest,"requested":amount,"reference":reference,"simulated":True},
                  actor=ledger.actor_of(user))
    return doc

def review(user,code,approved,note):
    require_demo()
    db=get_db()
    e=db.emergencies.find_one({"_id":code})
    if not e or e["state"]!="PENDING": raise ValueError("Alert is not awaiting review")
    if e["created_by"]==user["id"]: raise ValueError("A different administrator must review")
    if not 10<=len(note.strip())<=1000: raise ValueError("Record an evidence-review note")
    state="VERIFIED_SIMULATION" if approved else "REJECTED"
    res=db.emergencies.update_one({"_id":code,"state":"PENDING"},
        {"$set":{"state":state,"reviewed_by":user["id"],"review_note":note.strip(),"reviewed_at":cases.now()}})
    if res.modified_count!=1: raise ValueError("Alert changed; reload")
    ledger.append("emergency.reviewed",col="emergencies",ref_id=code,case_code=code,
                  facts={"reviewed_by":user["id"]},extra={"decision":state},actor=ledger.actor_of(user))
    return state

def release(user,code):
    require_demo()
    db=get_db()
    e=db.emergencies.find_one({"_id":code})
    if not e or e["state"]!="VERIFIED_SIMULATION": raise ValueError("An independently reviewed alert is required")
    c=cases.get(code)
    if e["created_by"]==user["id"] or not c or c["created_by"]==user["id"]:
        raise ValueError("A different administrator must authorize allocation")
    if db.flags.find_one({"case_code":code,"status":"open"}): raise ValueError("Resolve case warnings before allocation")
    amount=min(e["requested"],max(0,(c.get("cap") or 0)-c.get("raised",0)),fund.balance())
    if amount<1 or c["state"] not in cases.OPEN_FOR_DONATIONS:
        raise ValueError("No eligible funding gap or General Fund balance")
    # Claim once before allocating. Never auto-retry an uncertain financial operation.
    res=db.emergencies.update_one({"_id":code,"state":"VERIFIED_SIMULATION"},
        {"$set":{"state":"RELEASING","authorized_by":user["id"],"authorized_at":cases.now()}})
    if res.modified_count!=1: raise ValueError("Allocation already attempted")
    try:
        shares=fund.allocate(code,amount,user)
    except Exception as exc:
        db.emergencies.update_one({"_id":code},{"$set":{"state":"RECONCILE_REQUIRED"}})
        ledger.append("emergency.release_review_required",case_code=code,actor=ledger.actor_of(user))
        raise ValueError("Allocation not confirmed; reconcile records before any retry") from exc
    actual=sum(s["amount"] for s in shares)
    state="ALLOCATED" if actual==e["requested"] else "PARTIAL_ALLOCATED"
    db.emergencies.update_one({"_id":code},{"$set":{"state":state,"released":actual,
        "shares":[s["contribution_id"] for s in shares]}})
    ledger.append("emergency.allocated",col="emergencies",ref_id=code,case_code=code,
                  facts={"released":actual,"authorized_by":user["id"]},extra={"shares":[s["contribution_id"] for s in shares]},
                  actor=ledger.actor_of(user))
    return actual

@router.get("/admin/emergency")
def page(request:Request,user=Depends(require_role("admin")),msg:str="",err:str=""):
    return render(request,"emergency.html",{"records":OFFICIAL,"alerts":list(get_db().emergencies.find({},{"image":0}).sort("created_at",-1)),
        "cases":fund.suggestions(),"balance":fund.balance(),"enabled":get_settings().demo_tools and get_settings().payment_mode=="demo",
        "flash":msg or err or None,"flash_bad":bool(err)})

@router.post("/admin/emergency")
async def submit(case_code:str=Form(...),reference:str=Form(...),disaster:str=Form(...),district:str=Form(...),
                 families:int=Form(...),amount:int=Form(...),description:str=Form(...),photo:UploadFile=File(...),
                 user=Depends(require_role("admin"))):
    try:
        alert(user,case_code,reference,disaster,district,families,amount,description,await photo.read(4*1024*1024+1))
    except ValueError as exc: return go("/admin/emergency",err=str(exc))
    return go("/admin/emergency",msg="Emergency alert submitted for independent demo review")

@router.get("/admin/emergency/{code}/image")
def image(code:str,user=Depends(require_role("admin"))):
    e=get_db().emergencies.find_one({"_id":code})
    if not e: raise HTTPException(404,"Unknown alert")
    return Response(bytes(e["image"]),media_type=e["mime"],headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

@router.post("/admin/emergency/{code}/review")
def review_route(code:str,decision:str=Form(...),note:str=Form(...),user=Depends(require_role("admin"))):
    if decision not in ("approve","reject"): raise HTTPException(400,"Invalid decision")
    try: state=review(user,code,decision=="approve",note)
    except ValueError as exc: return go("/admin/emergency",err=str(exc))
    return go("/admin/emergency",msg=state)

@router.post("/admin/emergency/{code}/release")
def release_route(code:str,user=Depends(require_role("admin"))):
    try: amount=release(user,code)
    except ValueError as exc: return go("/admin/emergency",err=str(exc))
    return go("/admin/emergency",msg=f"Rs {amount:,} allocated through the existing General Fund")

def register(app):
    from app.core.web import add_template_dir,register_nav
    get_db().emergencies.create_index("image_hash",unique=True)
    app.include_router(router)
    add_template_dir(str(Path(__file__).parent/"templates"))
    register_nav("Emergency response","/admin/emergency",("admin",))
