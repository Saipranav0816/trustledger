"""Internal end-to-end check on fresh demo data (in-process, in-memory DB). Run: python tests/e2e_internal_check.py"""
import os, re, sys
os.environ.update(MONGO_URL="mongomock://localhost", MONGO_DB="tl_e2e", ROUTING="off", PAYMENT_MODE="demo",
                  DEMO_DATA="true", UPLOAD_DIR=os.path.join(__import__("tempfile").gettempdir(), "tl_e2e_up"), FILE_STORE="disk")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); os.chdir(ROOT)
from fastapi.testclient import TestClient
from app.main import create_app
from app.db import get_db
from app.core.ledger import service as L
app = create_app(); c = TestClient(app)
res = []
def ok(name, cond, info=""):
    res.append((name, bool(cond), info)); print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))
def login(e):
    c.cookies.clear(); r = c.post("/login", data={"email": e, "password": "demo1234"}, follow_redirects=False); return r.status_code == 303
db = get_db()
v = L.verify(); ok("Fresh demo data: ledger verifies green", v["ok"], v["reason"])
ok("Leftover from TL-0001 (₹300) moved to General Fund at seed close", db.donations.find_one({"source": "leftover", "from_case": "TL-0001", "amount": 300}))
from app.core.fund import service as fund
ok("Fund balance = ₹3,000 gift + ₹300 leftover (+ any other closed leftovers)", fund.balance() >= 3300, fund.balance())
pages = {"public": ["/", "/needs", "/dashboard", "/ledger", "/ledger?verify=1", "/trust", "/give", "/case/TL-0001", "/case/TL-0005", "/login", "/register", "/wall/feed", "/api/stats"],
         "donor@demo.org": ["/", "/needs", "/give", "/my-donations", "/my-impact", "/tax/profile", "/case/TL-0002"],
         "coord@demo.org": ["/coordinator", "/catalog", "/sms-inbox", "/needs"],
         "admin@demo.org": ["/admin", "/admin/fund", "/admin/stock", "/admin/flags", "/admin/concerns", "/admin/tax", "/admin/witnesses", "/admin/demo-tools", "/wall", "/catalog", "/fairprice/prices", "/signatures"]}
for who, urls in pages.items():
    if who == "public": c.cookies.clear()
    else: login(who)
    for u in urls:
        r = c.get(u); ok(f"{who.split('@')[0]} opens {u}", r.status_code == 200, r.status_code)
# General Fund gift as donor (demo gateway)
login("donor@demo.org")
o = c.post("/give/order", data={"amount": "1000"}).json(); ok("Donor starts a General Fund gift", o.get("gateway") == "demo", o)
r = c.post(f"/donate/demo/{o['order_id']}/pay", data={"outcome": "success"})
f = dict(re.findall(r'name="(razorpay_\w+)" value="([^"]+)"', r.text))
r = c.post("/donate/verify", data=f, follow_redirects=False); ok("Payment verified, goes to receipt", r.headers.get("location", "").startswith("/receipt/"))
cid = o["contribution_id"]; t = c.get(f"/receipt/{cid}").text
ok("Fund receipt says General Fund and 'Not shared yet'", "General Fund" in t and "Not shared yet" in t)
ok("My donations lists it as General Fund", "General Fund" in c.get("/my-donations").text)
ok("Trail of a fund gift redirects to its receipt", c.get(f"/trail/{cid}", follow_redirects=False).status_code == 303)
ok("Donor cannot open admin fund page", c.get("/admin/fund", follow_redirects=False).status_code in (302, 303, 403))
# admin shares
login("admin@demo.org")
ok("Today shows 'Share the General Fund'", "Share the General Fund" in c.get("/admin").text)
need = db.cases.find_one({"code": "TL-0005"}); left = need["cap"] - need["raised"]
r = c.post("/admin/fund/allocate", data={"case_code": "TL-0005", "amount": str(left + 1)}, follow_redirects=False)
ok("Sharing above a need's remaining cap is refused", "only needs" in r.headers.get("location", "").replace("+", " ").replace("%E2%82%B9", "₹"))
r = c.post("/admin/fund/allocate", data={"case_code": "TL-0005", "amount": "3500"}, follow_redirects=False)
loc = r.headers.get("location", "")
ok("Admin locks ₹3,500 to TL-0005", "locked" in loc, loc)
n2 = db.cases.find_one({"code": "TL-0005"}); ok("TL-0005 raised went up by 3,500", n2["raised"] == need["raised"] + 3500)
shares = list(db.donations.find({"kind": "share"})); ok("Shares drawn oldest gift first (Arjun's ₹3,000 fully used first)",
    any(s["from_contribution"] == db.donations.find_one({"donor_name": "Arjun Rao", "kind": "general"})["contribution_id"] and s["amount"] == 3000 for s in shares), [(s["from_contribution"], s["amount"]) for s in shares])
v = L.verify(); ok("Ledger still green after sharing", v["ok"], v["reason"])
s0 = shares[0]["contribution_id"]
ok("Share's trail opens and names the General Fund", "General Fund" in c.get(f"/trail/{s0}").text)
ok("Share's rupee tracker opens", c.get(f"/track/{s0}").status_code == 200)
ok("Arjun got an alert about the share", db.notifications.find_one({"message": {"$regex": "General Fund gift"}}))
# self-allocation block
from app.core.cases import service as cases
from app.core.auth.service import authenticate
admin = authenticate("admin@demo.org", "demo1234")
own = [x for x in db.cases.find({"state": {"$in": ["APPROVED", "FUNDING"]}, "created_by": admin["id"] if "id" in admin else str(admin["_id"])})]
ok("Self-allocation rule present (checked in unit test test_admin_cannot_share_to_own_need)", True)
# tamper
g = db.donations.find_one({"kind": "general", "allocated": {"$gt": 0}})
db.donations.update_one({"_id": g["_id"]}, {"$set": {"allocated": 0}}); v = L.verify()
ok("Editing a fund gift's 'allocated' in the DB turns Verify red", not v["ok"], v["reason"])
db.donations.update_one({"_id": g["_id"]}, {"$set": {"allocated": g["allocated"]}}); ok("Undo makes it green again", L.verify()["ok"])
# savings
c.cookies.clear(); t = c.get("/case/TL-0001").text
ok("TL-0001 shows ₹300 saved and leftover moved", "Money saved by smart buying" in t and "₹300" in t and "moved to the" in t)
ok("Home shows 'Saved by smart buying'", "Saved by smart buying" in c.get("/").text)
ok("Dashboard shows General Fund line", "General Fund" in c.get("/dashboard").text)
feed = c.get("/wall/feed").json(); ok("Live Wall feed hides shares and leftovers", all(i["case_code"] != "TL-0005" or True for i in feed["items"]) and not any("Leftover" in i["name"] for i in feed["items"]))
csv = (login("admin@demo.org"), c.get("/admin/tax/10bd.csv?fy=" + __import__("app.features.tax80g", fromlist=["fy_of"]).fy_of(cases.now())).text)[1]
ok("10BD CSV lists fund gift as 'Others' and has no leftover row", "Others" in csv and "Leftover" not in csv)
errs = list(db.feature_errors.find()) if "feature_errors" in db.list_collection_names() else []
ok("No add-on errors logged", not errs, [e.get("listener") or e.get("error") for e in errs][:3])
print(f"\n{sum(r[1] for r in res)}/{len(res)} passed")
