"""Field intake sync: authenticated, owner-bound UUID, deterministic ObjectId and replay checks.
Offline drafts are not delivered cases and never authorize money.
"""
import hashlib
import io
import json
import uuid
from pathlib import Path
from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse, Response
from PIL import Image
from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError
from markupsafe import Markup, escape
from app.core.auth.security import require_role
from app.core.cases import service as cases
from app.core.cases.models import NeedIn
from app.core.files import write_file, read_file
from app.core.ledger.service import canonical
from app.db import get_db

router=APIRouter()
MAX_PHOTO=4*1024*1024
STAFF=("coordinator","admin")

def private_photo(data):
    if not data: return None,None,None
    if len(data)>MAX_PHOTO: raise HTTPException(400,"Photo exceeds 4 MB")
    try:
        with Image.open(io.BytesIO(data)) as im:
            ext={"JPEG":".jpg","PNG":".png","WEBP":".webp"}[im.format]
            if im.width*im.height>16_000_000: raise ValueError("Image dimensions")
            im.verify()
    except Exception:
        raise HTTPException(400,"Invalid intake photo")
    digest=hashlib.sha256(data).hexdigest()
    return "intake_"+digest+ext,digest,data

def sync_need(user,owner_id,draft_id,need_json,photo_data=None):
    if owner_id!=user["id"]: raise HTTPException(403,"Draft belongs to a different account")
    try:
        draft=str(uuid.UUID(draft_id))
        if len(need_json)>30000: raise ValueError("Draft too large")
        need=NeedIn.model_validate_json(need_json)
        if len(need.items)>30: raise ValueError("Too many items")
    except (ValueError,ValidationError):
        raise HTTPException(422,"Invalid need draft: check required fields, phone, items and GPS")
    if sum(i.qty*i.unit_cost for i in need.items)<=0:
        raise HTTPException(422,"Estimated cost must be positive")
    name,photo_hash,data=private_photo(photo_data)
    digest=hashlib.sha256(canonical({"need":need.model_dump(),"photo":photo_hash}).encode()).hexdigest()
    oid=ObjectId(hashlib.sha256((user["id"]+"|"+draft).encode()).hexdigest()[:24])
    db=get_db()
    def existing():
        row=db.cases.find_one({"_id":oid})
        if row is None: return None
        if row.get("created_by")!=user["id"] or row.get("offline_digest")!=digest or row.get("offline_uuid")!=draft:
            raise HTTPException(409,"Draft ID reused with different content")
        if not db.ledger.find_one({"event":"case.created","ref_id":str(oid),"facts.offline_digest":digest}):
            raise HTTPException(409,"Case creation awaiting reconciliation; keep draft and contact admin")
        if name:
            stored=read_file(name)
            if stored is None or hashlib.sha256(stored).hexdigest()!=photo_hash:
                raise HTTPException(409,"Intake evidence missing or changed; contact admin")
        return {"code":row["code"],"state":row["state"],"replayed":True}
    prior=existing()
    if prior: return prior
    if name: write_file(name,data)
    try:
        result=cases.create(need,user,offline_meta={"_id":oid,"offline_uuid":draft,"offline_digest":digest,
            "intake_photo_sha256":photo_hash,"intake_photo_file":name})
    except DuplicateKeyError:
        prior=existing()
        if prior: return prior
        raise HTTPException(409,"Concurrent case creation; retain draft and retry")
    except cases.CaseError as exc:
        raise HTTPException(422,str(exc))
    return {"code":result["code"],"state":result["state"],"replayed":False}

@router.get("/coordinator/offline")
def launch(user=Depends(require_role(*STAFF))):
    return RedirectResponse("/static/field/index.html",status_code=303)

@router.get("/api/offline/session")
def session(user=Depends(require_role(*STAFF))):
    return JSONResponse({"owner_id":user["id"],"role":user["role"]},headers={"Cache-Control":"no-store"})

@router.post("/api/offline/sync")
async def sync(owner_id:str=Form(...),draft_id:str=Form(...),need_json:str=Form(...),
               photo:UploadFile|None=File(None),user=Depends(require_role(*STAFF))):
    data=await photo.read(MAX_PHOTO+1) if photo else None
    return sync_need(user,owner_id,draft_id,need_json,data)

@router.get("/offline/intake/{code}")
def intake(code:str,user=Depends(require_role(*STAFF))):
    c=cases.get(code)
    if not c or not c.get("intake_photo_file"): raise HTTPException(404,"No intake photo")
    if user["role"]!="admin" and c["created_by"]!=user["id"]: raise HTTPException(403,"Not your case")
    name=c["intake_photo_file"]
    data=read_file(name)
    if data is None or hashlib.sha256(data).hexdigest()!=c.get("intake_photo_sha256"):
        raise HTTPException(409,"Intake evidence missing or altered")
    mt={".jpg":"image/jpeg",".png":"image/png",".webp":"image/webp"}.get(Path(name).suffix,"application/octet-stream")
    return Response(data,media_type=mt,headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

def case_slot(request,case=None,**_):
    user=request.state.user
    if case and case.get("intake_photo_file") and user and (user["role"]=="admin" or case.get("created_by")==user["id"]):
        return Markup('<p class="card">Offline intake evidence (not delivery proof): <a href="/offline/intake/'+str(escape(case["code"]))+'">Review private intake photo</a></p>')
    return ""

def register(app):
    from app.core.web import register_nav,register_slot
    app.include_router(router)
    register_nav("Offline field app","/coordinator/offline",STAFF)
    register_slot("case_main",case_slot)
