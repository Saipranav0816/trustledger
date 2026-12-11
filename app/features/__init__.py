"""Loads the add-ons named in FEATURES (.env). Each add-on is app/features/<name>/
with a register(app) function. A broken add-on is logged and skipped; core still runs.
"""
import importlib
import logging

log = logging.getLogger("trustledger.features")

KNOWN = ["redflags", "qr", "dashboard", "notify", "myimpact", "concerns", "trust",
         "signatures", "thanks", "twofa", "voice", "catalog", "fairprice", "livewall", "tracker", "whatsapp", "tax80g", "smartfund", "fraudgraph", "ngoindex", "risk", "aiauditor", "emergency", "offlinefield"]

loaded: list[str] = []


def load_features(app, names: list[str]) -> list[str]:
    loaded.clear()
    for name in names:
        try:
            mod = importlib.import_module(f"app.features.{name}")
            mod.register(app)
            loaded.append(name)
        except Exception:
            log.exception("Add-on %s failed to load; skipping it", name)
    return loaded


def is_on(name: str) -> bool:
    return name in loaded
