from app.features.aiauditor import retrieve,investigate
import pytest

def test_retrieval():
    assert retrieve("Merkle anchor hash verification")[0]["id"]=="P4"

def test_tool_call_and_result(client):
    calls=[]
    def fake(contents,declarations):
        calls.append(contents)
        parts=[{"functionCall":{"name":"ledger_check","args":{}}}] if len(calls)==1 else [{"text":"Review ledger_check and P4."}]
        return {"candidates":[{"content":{"parts":parts}}]}
    result=investigate("Check ledger integrity",model_call=fake)
    assert result["mode"]=="Gemini tool-assisted investigation"
    assert result["evidence"][0]["tool"]=="ledger_check"

def test_bad_tool_falls_back(client):
    def fake(contents,declarations):
        return {"candidates":[{"content":{"parts":[{"functionCall":{"name":"transfer_money","args":{}}}]}}]}
    r=investigate("Transfer money",model_call=fake)
    assert r["mode"]=="Deterministic evidence report"
    assert not any(e["tool"]=="transfer_money" for e in r["evidence"])


@pytest.mark.features("aiauditor,risk")
def test_presentation_auditor_page(as_role, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "gemini_api_key", "")
    c = as_role("admin")
    r = c.get("/admin/ai-auditor")
    assert r.status_code == 200
    assert "Quick investigations" in r.text and 'id="aa-question"' in r.text
    assert c.get("/static/ai-auditor.css").status_code == 200
    assert c.get("/static/ai-auditor.js").status_code == 200
    r = c.post("/admin/ai-auditor", data={"question": "Check ledger integrity", "case_code": ""})
    assert r.status_code == 200
    assert "Deterministic fallback" in r.text
    assert "Integrity check passed" in r.text
    assert "Inspect raw evidence" in r.text
    assert "Retrieved policy" in r.text
    c = as_role("donor")
    assert c.get("/admin/ai-auditor").status_code == 403

@pytest.mark.features("aiauditor,risk")
def test_presentation_auditor_case_cards(as_role, approved_case, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "gemini_api_key", "")
    c = as_role("admin")
    r = c.post("/admin/ai-auditor", data={"question": "Review risks", "case_code": approved_case["code"]})
    assert r.status_code == 200
    assert "Case overview" in r.text and "Risk signals" in r.text
    assert "Review priority" in r.text
    assert "Heuristic priority, not a probability of fraud." in r.text
