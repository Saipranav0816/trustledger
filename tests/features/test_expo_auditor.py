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
