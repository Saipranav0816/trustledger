"""Read-only cross-case evidence graph."""
import hashlib
from collections import defaultdict
from pathlib import Path
from fastapi import APIRouter, Depends, Request
from app.core.auth.security import require_role
from app.core.web import render
from app.db import get_db
router = APIRouter()

def norm(v):
    return " ".join(str(v or "").casefold().split())

def build(cases, purchases, proofs, flags):
    nodes, edges, groups = {}, [], defaultdict(set)
    def entity(code, kind, value, label):
        if not value or code not in nodes:
            return
        key = kind + ":" + hashlib.sha256(str(value).encode()).hexdigest()[:24]
        nodes.setdefault(key, {"id":key,"kind":kind,"label":label,"risk":False})
        if code not in groups[key]:
            groups[key].add(code)
            edges.append({"source":code,"target":key})
        return key
    for c in cases:
        code=c["code"]
        nodes[code]={"id":code,"kind":"case","label":code,"risk":False}
        phone="".join(ch for ch in str(c.get("beneficiary",{}).get("phone") or "") if ch.isdigit())
        entity(code,"beneficiary",phone,"Beneficiary phone •"+phone[-2:])
        entity(code,"coordinator",c.get("created_by"),"Coordinator "+str(c.get("created_by_name") or ""))
    for p in purchases:
        code=p.get("case_code")
        vendor, invoice=norm(p.get("vendor")),norm(p.get("invoice_no"))
        entity(code,"vendor",vendor,"Vendor "+str(p.get("vendor") or ""))
        if vendor and invoice:
            entity(code,"invoice",vendor+"|"+invoice,"Invoice "+str(p["invoice_no"]))
        entity(code,"invoice file",p.get("invoice_sha256"),"Invoice file "+str(p.get("invoice_sha256") or "")[:8])
    for p in proofs:
        if p.get("kind")=="photo":
            entity(p.get("case_code"),"photo",p.get("sha256"),"Photo "+str(p.get("sha256") or "")[:8])
    leads=[]
    for key,codes in groups.items():
        n=nodes[key]
        if len(codes)>1 and n["kind"] in ("beneficiary","invoice","invoice file","photo"):
            n["risk"]=True
            for code in codes:
                nodes[code]["risk"]=True
            leads.append({"label":n["label"],"kind":n["kind"],"cases":sorted(codes)})
    for f in flags:
        code=f.get("case_code")
        if f.get("status")=="open" and code in nodes:
            nodes[code]["risk"]=True
            key=entity(code,"flag",str(f.get("_id") or code+str(f.get("rule"))),str(f.get("rule") or "Open flag"))
            nodes[key]["risk"]=True
    return {"nodes":list(nodes.values()),"edges":edges,"leads":leads}

@router.get("/admin/fraudgraph")
def page(request: Request,user=Depends(require_role("admin"))):
    db=get_db()
    cases=list(db.cases.find({"state":{"$ne":"REJECTED"}}).sort("code",1).limit(100))
    query={"case_code":{"$in":[c["code"] for c in cases]}}
    graph=build(cases,db.purchases.find(query).limit(500),db.proofs.find(query).limit(500),db.flags.find(query).limit(500))
    return render(request,"fraudgraph.html",{"graph":graph})

def register(app):
    from app.core.web import add_template_dir, register_nav
    app.include_router(router)
    add_template_dir(str(Path(__file__).parent/"templates"))
    register_nav("Fraud graph","/admin/fraudgraph",("admin",))
