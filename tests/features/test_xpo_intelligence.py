from app.features.smartfund import plan
from app.features.fraudgraph import build

def test_budget_and_exclusions():
    needs=[dict(code=str(i),title="Need",state="APPROVED",cap=100,raised=0,created_by="other") for i in range(3)]
    needs[1]["created_by"]="admin"
    p=plan(needs,50,"admin",{"2"})
    assert sum(r["recommended"] for r in p["rows"])==50
    assert len(p["held"])==2
    assert p["remaining"]==0

def test_graph_shared_phone_not_shared_vendor():
    cases=[{"code":c,"beneficiary":{"phone":"1234567890"},"created_by":"a"} for c in ("A","B")]
    purchases=[{"case_code":c,"vendor":"Shop","invoice_no":c} for c in ("A","B")]
    g=build(cases,purchases,[],[])
    assert len(g["leads"])==1
    assert g["leads"][0]["kind"]=="beneficiary"
    assert "1234567890" not in str(g)

def test_graph_duplicate_photo_and_flag():
    cases=[{"code":c} for c in ("A","B")]
    g=build(cases,[],[{"case_code":c,"kind":"photo","sha256":"same"} for c in ("A","B")],[{"case_code":"A","status":"open","rule":"TEST"}])
    assert g["leads"][0]["cases"]==["A","B"]
    assert all(n["risk"] for n in g["nodes"])
