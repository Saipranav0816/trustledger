from app.features.ngoindex import assess, sample_profiles
from app.features.risk import calculate

def test_benchmark_synthetic_is_explainable():
    profiles=sample_profiles()
    assert all(p["simulated"] and not p["rankable"] for p in profiles)
    assert profiles[0]["score"] > profiles[1]["score"] > profiles[2]["score"]
    assert profiles[-1]["confidence"]=="Insufficient"
    assert all(p["score"]==round(100*sum(x["got"] for x in p["parts"])/sum(x["max"] for x in p["parts"])) for p in profiles)

def test_unrated_without_evidence():
    assert assess("Empty",[],0,0,"Verified",False)["score"] is None

def test_risk_correlated_signals_not_counted_twice():
    cases=[{"code":c,"beneficiary":{"phone":"1234567890"}} for c in ("A","B")]
    purchases=[{"case_code":c,"vendor":"shop","invoice_no":"1","invoice_sha256":"same"} for c in ("A","B")]
    rows=calculate(cases,purchases,[],[{"case_code":"A","rule":"DUPLICATE_BENEFICIARY","status":"open"}])
    assert rows[0]["score"]==45 and rows[1]["score"]==45
    assert len(rows[0]["parts"])==2
    assert "1234567890" not in str(rows)
