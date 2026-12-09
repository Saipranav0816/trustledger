"""Refresh the fair-price snapshot from a CSV you downloaded (free, no key needed to download):

  * Dept. of Consumer Affairs daily retail prices: https://fcainfoweb.nic.in  (Reports -> Price report)
  * or a data.gov.in / Agmarknet commodity-price CSV (Agmarknet is per quintal: divide by 100)

Make a CSV with two columns, commodity,price_per_unit  (e.g. "Rice,46"), then run:
    python scripts/refresh_prices.py my_prices.csv "2026-12-09 DoCA"
Only items whose name matches an existing entry are updated; the rest of the file is kept.
"""
import csv
import json
import sys
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "app" / "features" / "fairprice" / "data" / "prices.json"


def main(csv_path: str, as_of: str) -> None:
    data = json.loads(FILE.read_text(encoding="utf-8"))
    by_name = {i["name"].lower(): i for i in data["items"]}
    changed = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) < 2:
                continue
            name, price = row[0].strip().lower(), row[1].strip()
            hit = by_name.get(name) or next((i for i in data["items"] if name in [m.lower() for m in i["match"]]), None)
            try:
                p = round(float(price))
            except ValueError:
                continue
            if hit and p > 0:
                hit["price"] = p
                changed += 1
    data["as_of"] = as_of
    FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Updated {changed} prices; snapshot dated {as_of}.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
