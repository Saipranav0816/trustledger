"""Comparative demonstration: one operational dataset and clearly labelled fictional NGOs.
No tenant identities, accounts, payment destinations or certifications are created."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import statistics
from fastapi import APIRouter, Request
from app.config import get_settings
from app.db import get_db
from app.core.ledger import service as ledger
from app.core.web import render

router = APIRouter()

def assess(name, cases, open_flags, overdue_concerns, integrity, simulated):
    # The same policy is used for every dataset. Volume is a separate indicator.
    closed = [c for c in cases if c["closed"]]
    proven = sum(c["spent"] for c in closed)
    overdue = sum(c["spent"] for c in cases if c["overdue"] and not c["closed"])
    spent = sum(c["spent"] for c in cases)
    days = [c["days"] for c in closed if c["days"] is not None]
    parts = []
    def part(label, got, maximum, detail):
        parts.append({"label": label, "got": round(got), "max": maximum, "detail": detail})
    if proven + overdue:
        part("Verified or overdue spending", 40*proven/(proven+overdue), 40,
             f"Rs {proven:,} verified; Rs {overdue:,} overdue")
    if days:
        med = statistics.median(days)
        part("Delivery speed", max(0,min(20,20*(60-med)/46)),20,f"Median {med:.1f} days")
    # Normalize penalties by active case count to avoid penalizing a larger NGO just for size.
    count = len(cases)
    if count:
        part("Open warning burden",20*max(0,1-open_flags/count),20,f"{open_flags} open / {count} cases")
        part("Overdue public concerns",20*max(0,1-overdue_concerns/count),20,f"{overdue_concerns} overdue / {count} cases")
    available = sum(p["max"] for p in parts)
    score = round(100*sum(p["got"] for p in parts)/available) if spent and closed and available else None
    n = len(closed)
    confidence = "Insufficient" if n<10 else "Low" if n<30 else "Moderate" if n<100 else "High"
    return {"name":name,"simulated":simulated,"score":score,"parts":parts,"confidence":confidence,
            "closed":n,"cases":count,"spent":spent,"proven":proven,"open_flags":open_flags,
            "integrity":integrity,"rankable":score is not None and n>=10 and integrity=="Verified"}

def live_profile():
    db = get_db()
    cutoff = (datetime.now(timezone.utc)-timedelta(days=14)).isoformat()
    rows=[]
    for c in db.cases.find({"state":{"$nin":["PENDING","REJECTED"]}}):
        bought=db.purchases.find_one({"case_code":c["code"]},sort=[("at",-1)])
        days=None
        if c["state"]=="CLOSED" and c.get("approved_at") and c.get("closed_at"):
            try:
                days=max(0,(datetime.fromisoformat(c["closed_at"])-datetime.fromisoformat(c["approved_at"])).total_seconds()/86400)
            except (ValueError,TypeError):
                pass
        rows.append({"closed":c["state"]=="CLOSED","spent":int(c.get("spent") or 0),
                     "overdue":bool(c["state"]=="ALLOCATED" and bought and bought.get("at","")<cutoff),"days":days})
    late=(datetime.now(timezone.utc)-timedelta(days=7)).isoformat()
    return assess(get_settings().ngo_name,rows,db.flags.count_documents({"status":"open"}),
                  db.concerns.count_documents({"status":"open","at":{"$lt":late}}),
                  "Verified" if ledger.verify()["ok"] else "Discrepancy",False)

def sample_profiles():
    # Generate case-level synthetic operational evidence; no hardcoded trust scores.
    profiles=[]
    for name,done,late,delay,flags,concerns in [
        ("Demo NGO A — Community relief",120,3,10,2,1),
        ("Demo NGO B — Education aid",45,15,25,8,3),
        ("Demo NGO C — Rural support",18,22,47,14,9),
        ("Demo NGO D — New organization",2,0,7,0,0)]:
        rows=[{"closed":True,"spent":1000+100*(i%5),"overdue":False,"days":delay+i%4} for i in range(done)]
        rows += [{"closed":False,"spent":1000,"overdue":True,"days":None} for _ in range(late)]
        profiles.append(assess(name,rows,flags,concerns,"Simulated — no external verification",True))
    return profiles

@router.get("/ngo-index")
def page(request: Request):
    return render(request,"ngoindex.html",{"profiles":[live_profile(),*sample_profiles()]})

@router.get("/api/ngo-index")
def api():
    return {"method":"benchmark-v1","profiles":[live_profile(),*sample_profiles()],
            "note":"Simulated NGOs are illustrative, not certified or donation destinations. Confidence thresholds are heuristic."}

def register(app):
    from app.core.web import add_template_dir,register_nav
    app.include_router(router)
    add_template_dir(str(Path(__file__).parent/"templates"))
    register_nav("NGO Trust Index","/ngo-index",("public",))
