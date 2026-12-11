"""T1 · Public anchor of the ledger.

Computes the Merkle root of all ledger entry hashes and writes anchors/YYYY-MM-DD.json.
A GitHub Action commits that file every night, so the repo's public, timestamped git
history proves what the ledger looked like on each day. If anyone later rewrites old
entries (even recomputing every hash), the root for that day no longer matches.

  python -m scripts.anchor            # write today's anchor file
  python -m scripts.anchor --check    # re-check every anchor file against the live ledger
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ANCHOR_DIR = Path(__file__).resolve().parent.parent / "anchors"


from verify import merkle_root


def ledger_hashes(db, upto_seq: int | None = None) -> list[str]:
    q = {"seq": {"$lte": upto_seq}} if upto_seq is not None else {}
    return [e["hash"] for e in db.ledger.find(q, {"hash": 1}).sort("seq", 1)]


def make_anchor(db) -> dict:
    rows = list(db.ledger.find({}, {"seq": 1, "hash": 1}).sort("seq", 1))
    if any(row["seq"] != i for i, row in enumerate(rows, 1)):
        raise ValueError("Cannot anchor a discontinuous ledger")
    hashes = [row["hash"] for row in rows]
    last = rows[-1] if rows else None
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
        try:
            a = json.loads(f.read_text())
            hashes = ledger_hashes(db, a["last_seq"])
            ok = (len(hashes) == a["entries"] == a["last_seq"] and
                  (hashes[-1] if hashes else None) == a["head_hash"] and
                  merkle_root(hashes) == a["merkle_root"])
            results.append({"file": f.name, "ok": ok, "last_seq": a["last_seq"]})
        except (OSError, KeyError, TypeError, ValueError):
            results.append({"file": f.name, "ok": False, "last_seq": None})
    return results


def main(argv):
    from app.db import get_db
    db = get_db()
    if "--check" in argv:
        res = check_all(db)
        for r in res:
            print(("OK   " if r["ok"] else "FAIL ") + f"{r['file']} (up to entry #{r['last_seq']})")
        return 0 if all(r["ok"] for r in res) else 1
    from app.config import get_settings
    from app.core.ledger.service import verify
    if get_settings().mongo_url.startswith("mongomock://"):
        print("Refusing to publish an ephemeral demo ledger")
        return 1
    if not verify()["ok"]:
        print("Refusing to anchor an invalid ledger")
        return 1
    a = make_anchor(db)
    if not a["entries"]:
        print("Refusing to anchor an empty ledger")
        return 1
    ANCHOR_DIR.mkdir(exist_ok=True)
    out = ANCHOR_DIR / f"{a['date']}-{a['last_seq']}-{a['merkle_root'][:12]}.json"
    if out.exists():
        print(f"Already anchored: {out.name}")
        return 0
    out.write_text(json.dumps(a, indent=2) + "\n")
    print(f"Wrote {out.name}: {a['entries']} entries, root {a['merkle_root']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
