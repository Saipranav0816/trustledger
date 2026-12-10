"""Gemini second opinion on prices: hidden without a key, parses grounded answers, falls back
without Search, and fails politely. Gemini itself is faked (no network in tests)."""
import io
import json
import urllib.error

import pytest

from app.features import aiprice


def _resp(payload, sources=True):
    cand = {"content": {"parts": [{"text": "```json\n" + json.dumps(payload) + "\n```"}]}}
    if sources:
        cand["groundingMetadata"] = {"groundingChunks": [{"web": {"uri": "https://example.in/rice", "title": "example.in"}}]}
    return {"candidates": [cand]}


ANSWER = {"items": [{"name": "Rice (kg)", "unit": "per kg", "low": 40, "high": 55, "typical": 48, "note": "sona masoori"}],
          "summary": "Prices look normal."}


@pytest.fixture(autouse=True)
def _clear():
    aiprice._cache.clear()
    yield
    aiprice._cache.clear()


@pytest.mark.features("fairprice,aiprice")
def test_hidden_without_key(client, as_role, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    as_role("coordinator")
    assert "Ask Gemini" not in client.get("/coordinator").text
    assert client.get("/aiprice/status").json()["enabled"] is False
    r = client.post("/aiprice/ask", json={"items": [{"name": "Rice (kg)", "qty": 5, "unit_cost": 60}]}).json()
    assert r["ok"] is False and "not set up" in r["error"]


@pytest.mark.features("fairprice,aiprice")
def test_grounded_answer_and_verdict(client, as_role, monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("GEMINI_API_KEY", "test-key"); get_settings.cache_clear()
    calls = []
    monkeypatch.setattr(aiprice, "_call", lambda prompt, search: calls.append(search) or _resp(ANSWER))
    as_role("coordinator")
    assert "Ask Gemini for a second opinion" in client.get("/coordinator").text
    r = client.post("/aiprice/ask", json={"items": [{"name": "Rice (kg)", "qty": 5, "unit_cost": 70}]}).json()
    assert r["ok"] and r["grounded"] and r["sources"][0]["uri"] == "https://example.in/rice"
    assert r["items"][0]["verdict"] == "above" and r["items"][0]["low"] == 40
    client.post("/aiprice/ask", json={"items": [{"name": "Rice (kg)", "qty": 5, "unit_cost": 70}]})
    assert calls == [True]  # second ask served from cache
    as_role("donor")
    assert client.post("/aiprice/ask", json={"items": []}).status_code in (401, 403)


@pytest.mark.features("fairprice,aiprice")
def test_falls_back_without_search_then_fails_politely(client, monkeypatch, as_role):
    from app.config import get_settings
    monkeypatch.setenv("GEMINI_API_KEY", "test-key"); get_settings.cache_clear()
    as_role("coordinator")

    def no_search(prompt, search):
        if search:
            raise urllib.error.HTTPError("u", 400, "tools not supported", {}, io.BytesIO(b""))
        return _resp(ANSWER, sources=False)
    monkeypatch.setattr(aiprice, "_call", no_search)
    r = client.post("/aiprice/ask", json={"items": [{"name": "Rice (kg)", "qty": 5, "unit_cost": 48}]}).json()
    assert r["ok"] and r["grounded"] is False and r["items"][0]["verdict"] == "fair"

    aiprice._cache.clear()
    def limited(prompt, search):
        raise urllib.error.HTTPError("u", 429, "quota", {}, io.BytesIO(b""))
    monkeypatch.setattr(aiprice, "_call", limited)
    r = client.post("/aiprice/ask", json={"items": [{"name": "Dal", "qty": 1, "unit_cost": 0}]}).json()
    assert r["ok"] is False and "free limit" in r["error"]

    monkeypatch.setattr(aiprice, "_call", lambda p, s: {"candidates": [{"content": {"parts": [{"text": "sorry"}]}}]})
    r = client.post("/aiprice/ask", json={"items": [{"name": "Oil", "qty": 1, "unit_cost": 0}]}).json()
    assert r["ok"] is False and "fair-price check" in r["error"]
