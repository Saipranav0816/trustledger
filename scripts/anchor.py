"""T1 · Public anchor of the ledger.

Computes the Merkle root of all ledger entry hashes and writes anchors/YYYY-MM-DD.json.
A GitHub Action commits that file every night, so the repo's public, timestamped git
history proves what the ledger looked like on each day. If anyone later rewrites old
entries (even recomputing every hash), the root for that day no longer matches.

  python -m scripts.anchor            # write today's anchor file
  python -m scripts.anchor --check    # re-check every anchor file against the live ledger
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ANCHOR_DIR = Path(__file__).resolve().parent.parent / "anchors"


def merkle_root(hashes: list[str]) -> str:
    if not hashes:
        return "0" * 64
    level = list(hashes)
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [hashlib.sha256((level[i] + level[i + 1]).encode()).hexdigest() for i in range(0, len(level), 2)]
    return level[0]


def ledger_hashes(db, upto_seq: int | None = None) -> list[str]:
    q = {"seq": {"$lte": upto_seq}} if upto_seq else {}
    return [e["hash"] for e in db.ledger.find(q, {"hash": 1}).sort("seq", 1)]


def make_anchor(db) -> dict:
    hashes = ledger_hashes(db)
    last = db.ledger.find_one(sort=[("seq", -1)])
    return {
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "entries": len(hashes),
        "last_seq": last["seq"] if last else 0,
        "head_hash": last["hash"] if last else None,
        "merkle_root": merkle_root(hashes),
    }


def check_all(db, folder: Path = ANCHOR_DIR) -> list[dict]:
    results = []
    for f in sorted(folder.glob("*.json")):
        a = json.loads(f.read_text())
        root = merkle_root(ledger_hashes(db, a["last_seq"])) if a["last_seq"] else "0" * 64
        results.append({"file": f.name, "ok": root == a["merkle_root"], "last_seq": a["last_seq"]})
    return results


def main(argv):
    from app.db import get_db
    db = get_db()
    if "--check" in argv:
        res = check_all(db)
        for r in res:
            print(("OK   " if r["ok"] else "FAIL ") + f"{r['file']} (up to entry #{r['last_seq']})")
        return 0 if all(r["ok"] for r in res) else 1
    a = make_anchor(db)
    ANCHOR_DIR.mkdir(exist_ok=True)
    out = ANCHOR_DIR / f"{a['date']}.json"
    out.write_text(json.dumps(a, indent=2) + "\n")
    print(f"Wrote {out.name}: {a['entries']} entries, root {a['merkle_root']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
