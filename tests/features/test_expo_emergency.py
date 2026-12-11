import pytest
from app.config import get_settings
from app.db import get_db
from app.features.emergency import alert,review,release,validate_image
from tests.conftest import jpeg_with_gps

def test_image_rejected():
    with pytest.raises(ValueError): validate_image(b"not an image")

def test_emergency_dual_control(approved_case):
    get_settings().payment_mode="demo"
    db=get_db()
    def user(email):
        u=db.users.find_one({"email":email}); u["id"]=str(u["_id"]); return u
    a,b=user("admin@demo.org"),user("admin2@demo.org")
    code=approved_case["code"]
    args=(a,code,"SIM-FLOOD-001","Flood","Demo district North",12,500,"Synthetic relief assessment",jpeg_with_gps(12.9,77.5))
    alert(*args)
    with pytest.raises(ValueError): review(a,code,True,"Reviewed demo evidence")
    with pytest.raises(ValueError): release(b,code)
    review(b,code,True,"Reviewed simulated reference and photo")
    with pytest.raises(ValueError): release(a,code)
    with pytest.raises(ValueError): release(b,code) # empty pool
    assert db.emergencies.find_one({"_id":code})["state"]=="VERIFIED_SIMULATION"


@pytest.mark.features("emergency")
def test_emergency_presentation_page(as_role, approved_case, monkeypatch):
    monkeypatch.setattr(get_settings(), "payment_mode", "demo")
    c=as_role("admin")
    r=c.get("/admin/emergency")
    assert r.status_code==200
    assert "Relief protocol" in r.text and "General Fund available" in r.text
    assert "Simulation only." in r.text and 'id="ed-reference"' in r.text
    assert c.get("/static/emergency-desk.css").status_code==200
    assert c.get("/static/emergency-desk.js").status_code==200
    code=approved_case["code"]
    r=c.post("/admin/emergency",data={"case_code":code,"reference":"SIM-FLOOD-001","disaster":"Flood","district":"Demo district North","families":12,"amount":500,"description":"Synthetic relief assessment"},files={"photo":("relief.jpg",jpeg_with_gps(12.9,77.5),"image/jpeg")},follow_redirects=False)
    assert r.status_code==303
    r=c.get("/admin/emergency")
    assert "Waiting for a different administrator" in r.text
    assert "Verify simulation</button>" not in r.text
    c=as_role("admin2")
    assert "Verify simulation</button>" in c.get("/admin/emergency").text
    c=as_role("donor")
    assert c.get("/admin/emergency").status_code==403
