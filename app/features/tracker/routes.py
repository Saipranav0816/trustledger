"""Road routes for the rupee tracker, from the free OSRM routing service (OpenStreetMap roads,
no key). Each leg (two points) is fetched once and kept:
  1. data/routes.json  - routes bundled with the app (written by scripts/fetch_routes.py), works offline
  2. route_cache       - MongoDB collection filled the first time a leg is needed
If routing is off or the service can't be reached, road() returns None and the page draws a
straight dashed line instead. Public OSRM asks for at most 1 request per second, so warm-up waits."""
import json
import logging
import threading
import time
import urllib.request
from pathlib import Path

from app.config import get_settings
from app.db import get_db

log = logging.getLogger("trustledger.tracker")
FILE = Path(__file__).parent / "data" / "routes.json"
_bundled: dict | None = None
_failed_until: dict[str, float] = {}
_lock = threading.Lock()


def key(a, b) -> str:
    return f"{a[0]:.4f},{a[1]:.4f}|{b[0]:.4f},{b[1]:.4f}"


def _bundle() -> dict:
    global _bundled
    if _bundled is None:
        try:
            _bundled = json.loads(FILE.read_text(encoding="utf-8"))
        except Exception:
            _bundled = {}
    return _bundled


def _fetch(a, b) -> list | None:
    s = get_settings()
    url = (f"{s.osrm_url.rstrip('/')}/route/v1/driving/{a[1]:.5f},{a[0]:.5f};{b[1]:.5f},{b[0]:.5f}"
           "?overview=full&geometries=geojson")
    req = urllib.request.Request(url, headers={"User-Agent": "TrustLedger-rupee-tracker/1.0"})
    with _lock:  # one request at a time, at most one per second
        with urllib.request.urlopen(req, timeout=4) as r:
            data = json.loads(r.read().decode())
        time.sleep(1)
    if data.get("code") != "Ok" or not data.get("routes"):
        return None
    coords = data["routes"][0]["geometry"]["coordinates"]  # [lng, lat]
    step = max(1, len(coords) // 400)  # keep pages light: at most ~400 points per leg
    pts = [[round(c[1], 5), round(c[0], 5)] for c in coords[::step]]
    if pts[-1] != [round(coords[-1][1], 5), round(coords[-1][0], 5)]:
        pts.append([round(coords[-1][1], 5), round(coords[-1][0], 5)])
    return pts


def road(a, b, fetch: bool = True) -> list | None:
    """[[lat, lng], ...] along roads from a to b, or None."""
    k = key(a, b)
    if k in _bundle():
        return _bundle()[k]
    try:
        row = get_db().route_cache.find_one({"key": k})
    except Exception:
        row = None
    if row:
        return row["points"]
    if not fetch or get_settings().routing != "osrm" or _failed_until.get(k, 0) > time.time():
        return None
    try:
        pts = _fetch(a, b)
    except Exception as e:  # offline, blocked, slow: fall back to a straight line
        log.info("routing failed for %s: %s", k, e)
        _failed_until[k] = time.time() + 600
        return None
    if pts:
        get_db().route_cache.update_one({"key": k}, {"$set": {"key": k, "points": pts, "source": "osrm"}}, upsert=True)
    return pts


def warm(pairs) -> int:
    n = 0
    for a, b in pairs:
        if road(a, b):
            n += 1
    return n


def warm_in_background(pairs) -> None:
    if get_settings().routing != "osrm":
        return
    threading.Thread(target=warm, args=(list(pairs),), daemon=True).start()
