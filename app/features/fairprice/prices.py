"""Looks up items in the market-price snapshot and predicts a fair cost.

"Rice (kg)" x 25 at ₹55  -> fair ₹45/kg -> fair ₹1,125, entered ₹1,375 -> 22% above.
A size in the item name is understood: "Rice 25 kg bag" x 1 counts as 25 kg; "Oil 500 ml" as 0.5 litre.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).parent / "data" / "prices.json"
L = r"A-Za-zऀ-ॿಀ-೿"


@lru_cache
def snapshot() -> dict:
    return json.loads(FILE.read_text(encoding="utf-8"))


def _match(name: str):
    low = name.lower()
    best = None
    for it in snapshot()["items"]:
        for w in it["match"]:
            if re.search(rf"(?<![{L}]){re.escape(w.lower())}(?![{L}])", low) and (not best or len(w) > best[1]):
                best = (it, len(w))
    return best[0] if best else None


def _size(name: str, unit: str) -> float:
    """How many snapshot units one item of this name is (1 if no size is written)."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(kg|kilo|g|gm|grams?|l|ltr|litres?|liters?|ml)\b", name.lower())
    if not m or "(kg)" in name.lower() or "(litre)" in name.lower():
        return 1.0
    n, u = float(m.group(1)), m.group(2)
    if u in ("g", "gm", "gram", "grams", "ml"):
        n = n / 1000
    return n or 1.0


def check(items: list[dict]) -> dict:
    snap = snapshot()
    rows, fair_m, entered_m, all_matched = [], 0, 0, True
    for i in items:
        name = str(i.get("name") or "").strip()
        if not name:
            continue
        try:
            qty, cost = max(0, int(float(i.get("qty") or 0))), max(0, int(float(i.get("unit_cost") or 0)))
        except ValueError:
            qty, cost = 0, 0
        m = _match(name)
        if not m:
            all_matched = False
            rows.append({"name": name, "matched": None})
            continue
        size = _size(name, m["unit"])
        fair_unit = round(m["price"] * size)
        fair_m += fair_unit * qty
        entered_m += cost * qty
        rows.append({"name": name, "matched": m["name"], "market_unit": m["unit"], "market_price": m["price"],
                     "size": size, "fair_unit": fair_unit, "qty": qty, "entered_unit": cost,
                     "over_pct": round(100 * (cost - fair_unit) / fair_unit) if fair_unit and cost else None})
    over = round(100 * (entered_m - fair_m) / fair_m) if fair_m and entered_m else None
    return {"rows": rows, "fair_matched": fair_m, "entered_matched": entered_m, "over_pct": over,
            "all_matched": all_matched and bool(rows), "tolerance_pct": snap["tolerance_pct"],
            "as_of": snap["as_of"]}
