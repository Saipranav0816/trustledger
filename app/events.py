"""Tiny event bus. Core calls emit(); add-ons subscribe with @on(name).

Rules (docs/01_PLAN.md §5b): core never imports add-ons; every listener runs inside
try/except, and an error is logged to the `feature_errors` collection instead of
breaking the core request.
"""
import logging
import traceback
from collections import defaultdict
from datetime import datetime, timezone

log = logging.getLogger("trustledger.events")

EVENT_NAMES = {
    "case.created", "case.approved", "case.rejected", "donation.paid",
    "purchase.recorded", "stock.moved", "proof.photo_uploaded",
    "proof.invoice_uploaded", "proof.otp_verified", "case.closed",
    "case.sent_back", "ledger.appended", "fund.leftover_moved",
}

_listeners: dict[str, list] = defaultdict(list)


def on(name: str):
    if name not in EVENT_NAMES:
        raise ValueError(f"Unknown event {name}")

    def deco(fn):
        _listeners[name].append(fn)
        return fn

    return deco


def emit(name: str, data: dict) -> None:
    for fn in list(_listeners.get(name, [])):
        try:
            fn(data)
        except Exception as exc:  # never let an add-on break core
            log.exception("listener %s failed for %s", getattr(fn, "__name__", fn), name)
            try:
                from app.db import get_db

                get_db().feature_errors.insert_one({
                    "event": name,
                    "listener": f"{fn.__module__}.{fn.__name__}",
                    "error": repr(exc),
                    "trace": traceback.format_exc()[-2000:],
                    "at": datetime.now(timezone.utc).isoformat(),
                })
            except Exception:
                pass


def clear() -> None:
    _listeners.clear()
