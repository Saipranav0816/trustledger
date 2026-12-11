"""Read-only investigation priority. A heuristic, NOT probability or proof of fraud."""
from pathlib import Path
from fastapi import APIRouter, Depends, Request
from app.core.auth.security import require_role
from app.core.web import render
from app.db import get_db
from app.features.fraudgraph import build

router=APIRouter()
WEIGHTS={"beneficiary":15,"invoice":30,"invoice file":30,"photo":25,
         "location":25,"old photo":15,"price":15,"other flag":10}
RULES={"DUPLICATE_BENEFICIARY":"beneficiary","INVOICE_REUSED":"invoice file",
       "PHOTO_REUSED":"photo","PHOTO_FAR_FROM_SITE":"location","PHOTO_TOO_OLD":"old photo",
       "INVOICE_OVER_ESTIMATE":"price","ABOVE_FAIR_PRICE":"price","BILL_ABOVE_MARKET":"price"}

def calculate(cases, purchases, proofs, flags):
    flags=list(flags); cases=list(cases)
    graph=build(cases,list(purchases),list(proofs),flags)
    signals={c["code"]:{} for c in cases}
    for lead in graph["leads"]:
        for code in lead["cases"]:
            signals[code].setdefault(lead["kind"],set()).add("Cross-case "+lead["kind"]+" match")
    for f in flags:
        if f.get("status")!="open" or f.get("case_code") not in signals: continue
        signals[f["case_code"]].setdefault(RULES.get(f.get("rule"),"other flag"),set()).add(str(f.get("rule","Open flag")))
    out=[]
    for code,groups in signals.items():
        # Multiple correlated invoice signals are capped as a group, not blindly summed.
        if "invoice" in groups and "invoice file" in groups:
            groups["invoice file"].update(groups.pop("invoice"))
        parts=[{"signal":k,"points":WEIGHTS.get(k,10),"evidence":sorted(v)} for k,v in sorted(groups.items())]
        score=min(100,sum(p["points"] for p in parts))
        out.append({"code":code,"score":score,"parts":parts,
                    "level":"High" if score>=50 else "Review" if score else "No signal in scanned records"})
    return sorted(out,key=lambda r:(-r["score"],r["code"]))

def current():
    db=get_db()
    cases=list(db.cases.find({"state":{"$ne":"REJECTED"}}).sort("code",1).limit(100))
    q={"case_code":{"$in":[c["code"] for c in cases]}}
    return calculate(cases,db.purchases.find(q).limit(500),db.proofs.find(q).limit(500),
                     db.flags.find({**q,"status":"open"}).limit(500))

@router.get("/admin/risk")
def page(request:Request,user=Depends(require_role("admin"))):
    return render(request,"risk.html",{"rows":current()})

def register(app):
    from app.core.web import add_template_dir,register_nav
    app.include_router(router)
    add_template_dir(str(Path(__file__).parent/"templates"))
    register_nav("Risk review","/admin/risk",("admin",))
