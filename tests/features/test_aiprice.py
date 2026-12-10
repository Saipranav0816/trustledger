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
    monkeypatch.setattr(aiprice, "_call", lambda prompt, search: calls.append(search) or {**_resp(ANSWER), "_grounded": search})
    as_role("coordinator")
    assert "Ask Gemini for a second opinion" in client.get("/coordinator").text
    r = client.post("/aiprice/ask", json={"items": [{"name": "Rice (kg)", "qty": 5, "unit_cost": 70}]}).json()
    assert r["ok"] and r["grounded"] and r["sources"][0]["uri"] == "https://example.in/rice"
    assert r["items"][0]["verdict"] == "above" and r["items"][0]["low"] == 40
    client.post("/aiprice/ask", json={"items": [{"name": "Rice (kg)", "qty": 5, "unit_cost": 70}]})
    assert calls == [True]  # second ask served from cache
    as_role("donor")
    assert client.post("/aiprice/ask", json={"items": []}).status_code in (401, 403)


def _err(code, msg="quota"):
    body = json.dumps({"error": {"message": msg}}).encode()
    return urllib.error.HTTPError("u", code, msg, {}, io.BytesIO(body))


@pytest.mark.features("fairprice,aiprice")
def test_falls_back_without_search_then_fails_politely(client, monkeypatch, as_role):
    from app.config import get_settings
    monkeypatch.setenv("GEMINI_API_KEY", "test-key"); get_settings.cache_clear()
    aiprice._working_model.clear()
    as_role("coordinator")
    monkeypatch.setattr(aiprice, "_list_models", lambda: [])
    calls = []

    def search_has_no_quota(model, prompt, search):
        calls.append((model, search))
        if search:
            raise _err(429, "Quota exceeded for google_search, limit: 0")
        return _resp(ANSWER, sources=False)
    monkeypatch.setattr(aiprice, "_call_model", search_has_no_quota)
    r = client.post("/aiprice/ask", json={"items": [{"name": "Rice (kg)", "qty": 5, "unit_cost": 48}]}).json()
    assert r["ok"] and r["grounded"] is False and r["items"][0]["verdict"] == "fair"
    assert calls == [("gemini-2.5-flash-lite", True), ("gemini-2.5-flash-lite", False)]

    aiprice._cache.clear(); aiprice._working_model.clear(); calls.clear()

    def model_has_no_quota(model, prompt, search):
        calls.append((model, search))
        if model == "gemini-2.5-flash-lite":
            raise _err(429, "limit: 0")
        return _resp(ANSWER)
    monkeypatch.setattr(aiprice, "_call_model", model_has_no_quota)
    r = client.post("/aiprice/ask", json={"items": [{"name": "Dal", "qty": 1, "unit_cost": 0}]}).json()
    assert r["ok"] and r["model"] == aiprice.FALLBACK_MODELS[0] and r["grounded"]

    aiprice._cache.clear(); aiprice._working_model.clear(); calls.clear()
    monkeypatch.setattr(aiprice, "_call_model", lambda m, p, s: calls.append(1) or (_ for _ in ()).throw(_err(429, "Quota exceeded, limit: 0")))
    r = client.post("/aiprice/ask", json={"items": [{"name": "Oil", "qty": 1, "unit_cost": 0}]}).json()
    assert r["ok"] is False and "free limit" in r["error"] and "limit: 0" in r["error"]
    assert len(calls) <= aiprice.MAX_CALLS

    aiprice._cache.clear(); aiprice._working_model.clear()
    monkeypatch.setattr(aiprice, "_call_model", lambda m, p, s: {"candidates": [{"content": {"parts": [{"text": "sorry"}]}}]})
    r = client.post("/aiprice/ask", json={"items": [{"name": "Ghee", "qty": 1, "unit_cost": 0}]}).json()
    assert r["ok"] is False and "fair-price check" in r["error"]
    aiprice._working_model.clear()


@pytest.mark.features("fairprice,aiprice")
def test_404_model_falls_back_to_a_listed_model(client, monkeypatch, as_role):
    from app.config import get_settings
    monkeypatch.setenv("GEMINI_API_KEY", "test-key"); get_settings.cache_clear()
    aiprice._working_model.clear()
    as_role("coordinator")
    tried = []

    def call_model(model, prompt, search):
        tried.append(model)
        if model != "gemini-9-flash-lite":
            raise urllib.error.HTTPError("u", 404, "not found", {}, io.BytesIO(b""))
        return _resp(ANSWER)
    monkeypatch.setattr(aiprice, "_call_model", call_model)
    monkeypatch.setattr(aiprice, "_list_models", lambda: ["gemini-9-flash-lite", "gemini-9-flash"])
    r = client.post("/aiprice/ask", json={"items": [{"name": "Rice (kg)", "qty": 5, "unit_cost": 48}]}).json()
    assert r["ok"] and r["model"] == "gemini-9-flash-lite"
    assert tried[0] == "gemini-2.5-flash-lite" and tried[-1] == "gemini-9-flash-lite"
    assert client.get("/aiprice/status").json()["last_working_model"] == "gemini-9-flash-lite"

    aiprice._cache.clear(); aiprice._working_model.clear()
    monkeypatch.setattr(aiprice, "_call_model", lambda m, p, s: (_ for _ in ()).throw(urllib.error.HTTPError("u", 404, "nf", {}, io.BytesIO(b""))))
    monkeypatch.setattr(aiprice, "_list_models", lambda: [])
    r = client.post("/aiprice/ask", json={"items": [{"name": "Dal", "qty": 1, "unit_cost": 0}]}).json()
    assert r["ok"] is False and "No Gemini model" in r["error"]
    aiprice._working_model.clear()


def test_list_models_ranking(monkeypatch):
    payload = {"models": [
        {"name": "models/gemini-3.6-flash", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-3.8-flash-tts", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-3-flash-preview", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]}]}

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(aiprice.urllib.request, "urlopen", lambda req, timeout=0: R(json.dumps(payload).encode()))
    assert aiprice._list_models() == ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3-flash-preview"]
