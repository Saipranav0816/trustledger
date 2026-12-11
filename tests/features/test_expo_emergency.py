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
