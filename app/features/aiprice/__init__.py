"""AI second opinion on prices (optional). Adds an "Ask Gemini for a second opinion" button under
the fair-price check on the need form. Gemini (free tier, grounded in Google Search when the model
allows it) returns a typical Indian retail price range per item, shown next to what the coordinator
typed. It is only advice, clearly labelled as an AI estimate: it never raises flags, never writes to
core data, and the rule-based fair-price check stays the official one. No GEMINI_API_KEY = the
button is not shown. Own data: an in-memory cache of answers (1 hour), nothing in the database."""
import hashlib
import json
import logging
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import APIRouter, Body, Depends
from markupsafe import Markup

from app.config import get_settings
from app.core.auth.security import require_role
from app.core.web import templates

log = logging.getLogger("trustledger.aiprice")
router = APIRouter()
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
LIST = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=200"
# tried in order if GEMINI_MODEL is not found (404); then the key's own model list is used
FALLBACK_MODELS = ["gemini-flash-lite-latest", "gemini-flash-latest", "gemini-3.5-flash-lite",
                   "gemini-3.6-flash", "gemini-3.1-flash-lite", "gemini-2.5-flash"]
CACHE_SECONDS = 3600
_cache: dict[str, tuple[float, dict]] = {}

PROMPT = """You help a small Indian NGO check that prices are fair before it buys items for a poor family
near Bengaluru, Karnataka. For each item below, give the typical RETAIL price in Indian rupees for ONE
unit as written (e.g. per kg, per litre, per piece, per bag) in Karnataka right now. Use current
online/market prices if you can see them. Be realistic, not optimistic.

Items (name | quantity | price the coordinator typed per unit, 0 = not typed):
{rows}

Reply with ONLY this JSON, no other text:
{{"items":[{{"name":"<as given>","unit":"<per kg / per piece ...>","low":<number>,"high":<number>,"typical":<number>,"note":"<max 12 words>"}}],"summary":"<one short sentence>"}}"""


def enabled() -> bool:
    return bool(get_settings().gemini_api_key.strip())


_working_model: dict[str, str] = {}   # model that answered last time (found automatically after a 404)
SKIP = ("tts", "live", "audio", "image", "transcribe", "embedding", "translate", "thinking", "vision", "aqa")


def _list_models() -> list[str]:
    """Models this key may call with generateContent, best-first: flash-lite, then flash, newest first."""
    req = urllib.request.Request(LIST, headers={"x-goog-api-key": get_settings().gemini_api_key.strip()})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode())
    names = []
    for m in data.get("models", []):
        name = m.get("name", "").split("/")[-1]
        if "generateContent" in (m.get("supportedGenerationMethods") or []) and "gemini" in name \
                and "flash" in name and not any(k in name for k in SKIP):
            names.append(name)

    def rank(n):
        ver = [float(x) for x in re.findall(r"gemini-(\d+(?:\.\d+)?)", n)[:1]] or [0.0]
        return (0 if "preview" not in n and "exp" not in n else 1, 0 if "lite" in n else 1, -ver[0])
    return sorted(set(names), key=rank)


def _models_to_try() -> list[str]:
    first = _working_model.get("name") or get_settings().gemini_model
    out = [first]
    for m in FALLBACK_MODELS:
        if m not in out:
            out.append(m)
    return out


class GeminiError(Exception):
    def __init__(self, code: int, reason: str = ""):
        super().__init__(f"{code} {reason}")
        self.code, self.reason = code, reason


def _reason(e: urllib.error.HTTPError) -> str:
    """Google's own error text (e.g. which quota was hit), short and without the key."""
    try:
        msg = json.loads(e.read().decode() or "{}").get("error", {}).get("message", "")
    except Exception:
        msg = ""
    return re.sub(r"\s+", " ", msg)[:220]


MAX_CALLS = 8


def _call(prompt: str, search: bool) -> dict:
    """Ask Gemini, trying until one answers:
    for each model: with Google Search first (if on), then without it.
    404 = model not on this key, 429 = no free quota for that model/tool, 400 with Search = tool
    not allowed: all move on to the next try. Models: GEMINI_MODEL, the last one that worked,
    backups, then the models the key actually lists. The working model is remembered."""
    tried, calls, last = [], 0, None
    candidates = _models_to_try()
    listed = False
    while calls < MAX_CALLS:
        if not candidates and not listed:
            listed = True
            try:
                candidates = [m for m in _list_models() if m not in tried][:4]
            except Exception as le:
                log.warning("gemini list models failed: %r", le)
        if not candidates:
            break
        model = candidates.pop(0)
        if model in tried:
            continue
        tried.append(model)
        for use_search in ([True, False] if search else [False]):
            if calls >= MAX_CALLS:
                break
            calls += 1
            try:
                resp = _call_model(model, prompt, use_search)
                _working_model["name"] = model
                resp["_model"], resp["_grounded"] = model, use_search
                return resp
            except urllib.error.HTTPError as e:
                last = GeminiError(e.code, _reason(e))
                log.warning("gemini %s search=%s -> %s %s", model, use_search, e.code, last.reason)
                if e.code in (401, 403):
                    raise last
                if e.code == 404:
                    break          # this model isn't available: next model
                if e.code in (400, 429):
                    continue       # try without Search, then the next model
                raise last
    raise last or GeminiError(404, "no model answered")


def _call_model(model: str, prompt: str, search: bool) -> dict:
    s = get_settings()
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2}}
    if search:
        body["tools"] = [{"google_search": {}}]
    req = urllib.request.Request(API.format(model=model), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "x-goog-api-key": s.gemini_api_key.strip()}, method="POST")
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())


def _parse(resp: dict) -> tuple[dict, list[dict]]:
    cand = (resp.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in answer")
    data = json.loads(m.group(0))
    sources = []
    for ch in (cand.get("groundingMetadata") or {}).get("groundingChunks", []) or []:
        web = ch.get("web") or {}
        if web.get("uri") and len(sources) < 4:
            sources.append({"title": web.get("title") or "source", "uri": web["uri"]})
    return data, sources


def _num(v):
    try:
        return round(float(v))
    except (TypeError, ValueError):
        return None


def ask(items: list[dict]) -> dict:
    rows = [i for i in items if str(i.get("name") or "").strip()][:12]
    if not enabled():
        return {"ok": False, "error": "The Gemini second opinion is not set up on this server (no GEMINI_API_KEY)."}
    if not rows:
        return {"ok": False, "error": "Add at least one item first."}
    clean = [{"name": str(i["name"]).strip()[:60], "qty": _num(i.get("qty")) or 1,
              "unit_cost": _num(i.get("unit_cost")) or 0} for i in rows]
    key = hashlib.sha256(json.dumps(clean, sort_keys=True).encode()).hexdigest()
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    prompt = PROMPT.format(rows="\n".join(f"- {c['name']} | {c['qty']} | {c['unit_cost']}" for c in clean))
    s = get_settings()
    try:
        resp = _call(prompt, s.gemini_search)
        grounded = bool(resp.get("_grounded"))
        data, sources = _parse(resp)
    except GeminiError as e:
        log.warning("gemini gave up: %s %s", e.code, e.reason)
        msg = {400: "Gemini did not accept the request (check GEMINI_MODEL).",
               404: "No Gemini model was found for this key (set GEMINI_MODEL in Render, see /aiprice/status).",
               401: "The Gemini key was refused (check GEMINI_API_KEY).",
               403: "The Gemini key was refused (check GEMINI_API_KEY).",
               429: "Gemini's free limit was reached for every model tried."}.get(e.code, f"Gemini error {e.code}.")
        if e.reason:
            msg += f" Google says: {e.reason}"
        return {"ok": False, "error": msg}
    except Exception as e:  # network, timeout, bad JSON: the form keeps working
        log.warning("gemini failed: %r", e)
        return {"ok": False, "error": "Could not get an answer from Gemini right now. The fair-price check above still works."}
    out = []
    by_name = {c["name"].lower(): c for c in clean}
    for it in data.get("items") or []:
        name = str(it.get("name") or "")[:60]
        typed = (by_name.get(name.lower()) or {}).get("unit_cost") or 0
        low, high, typical = _num(it.get("low")), _num(it.get("high")), _num(it.get("typical"))
        verdict = None
        if typed and high:
            verdict = "above" if typed > high * 1.1 else ("below" if low and typed < low * 0.9 else "fair")
        out.append({"name": name, "unit": str(it.get("unit") or "")[:30], "low": low, "high": high,
                    "typical": typical, "typed": typed or None, "verdict": verdict,
                    "note": str(it.get("note") or "")[:120]})
    result = {"ok": True, "items": out, "summary": str(data.get("summary") or "")[:200],
              "grounded": grounded and bool(sources), "sources": sources, "model": resp.get("_model") or s.gemini_model,
              "asked_at": time.strftime("%d %b %Y %H:%M UTC", time.gmtime())}
    _cache[key] = (time.time(), result)
    return result


@router.post("/aiprice/ask")
def ask_route(payload: dict = Body(...), user=Depends(require_role("coordinator", "admin"))):
    return ask(payload.get("items") or [])


@router.get("/aiprice/status")
def status(check: int = 0):
    """`/aiprice/status?check=1` also lists the models this key can use (helps pick GEMINI_MODEL)."""
    out = {"enabled": enabled(), "model": get_settings().gemini_model,
           "last_working_model": _working_model.get("name")}
    if check and enabled():
        try:
            out["available_flash_models"] = _list_models()
        except urllib.error.HTTPError as e:
            out["error"] = f"Google returned {e.code} (check the key)"
        except Exception as e:
            out["error"] = f"Could not reach Google: {e.__class__.__name__}"
    return out


def form_slot(request, **_):
    if not enabled():
        return Markup("")
    return Markup(templates.get_template("aiprice_box.html").render(model=_working_model.get("name") or get_settings().gemini_model))


def register(app):
    from app.core.web import add_template_dir, register_slot

    app.include_router(router)
    add_template_dir(str(Path(__file__).parent / "templates"))
    register_slot("need_form", form_slot)
