import json
import uuid
from app.db import get_db
from app.features.offlinefield import router
from app.core.ledger.service import verify
from tests.conftest import jpeg_with_gps

def test_offline_sync_replay_and_owner(client,as_role):
    client.app.include_router(router)
    c=as_role("coordinator")
    owner=c.get("/api/offline/session").json()["owner_id"]
    payload={"title":"Offline school kit","description":"Test field intake","beneficiary":{"name":"Test family","phone":"9876543212","village":"Test village"},
             "items":[{"name":"Kit","qty":1,"unit_cost":500}],"lat":12.9,"lng":77.5}
    data={"owner_id":owner,"draft_id":str(uuid.uuid4()),"need_json":json.dumps(payload)}
    photo=jpeg_with_gps(12.9,77.5)
    def post(d=data):
        return c.post("/api/offline/sync",data=d,files={"photo":("p.jpg",photo,"image/jpeg")})
    first=post(); assert first.status_code==200,first.text
    result=first.json(); assert result["state"]=="PENDING" and not result["replayed"]
    second=post(); assert second.json()["replayed"] and second.json()["code"]==result["code"]
    assert get_db().cases.count_documents({"offline_uuid":data["draft_id"]})==1
    assert get_db().ledger.count_documents({"event":"case.created","case_code":result["code"]})==1
    changed={**data,"need_json":json.dumps({**payload,"title":"Different intake"})}
    assert post(changed).status_code==409
    assert c.get("/offline/intake/"+result["code"]).content==photo
    assert verify()["ok"]
    c=as_role("donor")
    assert post().status_code==403
    c=as_role("admin")
    assert post().status_code==403
