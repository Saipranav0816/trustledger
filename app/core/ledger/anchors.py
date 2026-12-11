"""Hash-only verification API. No raw ledger payloads, actor emails or beneficiary data."""
import json
from fastapi import APIRouter, HTTPException, Request
from app.core.web import render
from app.db import get_db
from scripts.anchor import ANCHOR_DIR, check_all, ledger_hashes, make_anchor
from verify import inclusion_proof, merkle_root

router = APIRouter()

@router.get("/anchors")
def page(request: Request):
    return render(request, "anchors.html", {"anchors": check_all(get_db())})

@router.get("/api/anchors")
def anchors():
    # These files are present in the deployed checkout, not proof of independent publication.
    result = []
    for row in check_all(get_db()):
        try:
            a = json.loads((ANCHOR_DIR / row["file"]).read_text())
            result.append({"file": row["file"], "matches_live_prefix": row["ok"],
                           "entries": a["entries"], "last_seq": a["last_seq"],
                           "head_hash": a["head_hash"], "merkle_root": a["merkle_root"],
                           "created_at": a["created_at"]})
        except (OSError, KeyError, TypeError, ValueError):
            result.append({"file": row["file"], "matches_live_prefix": False})
    return result

@router.get("/api/anchors/{filename}/proof/{seq}")
def proof(filename: str, seq: int):
    import re
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:-[0-9]+-[0-9a-f]{12})?\.json", filename):
        raise HTTPException(404, "Unknown anchor")
    try:
        a = json.loads((ANCHOR_DIR / filename).read_text())
    except (OSError, ValueError):
        raise HTTPException(404, "Unknown anchor")
    try:
        hashes = ledger_hashes(get_db(), a["last_seq"])
        if len(hashes) != a["entries"] or a["entries"] != a["last_seq"] or merkle_root(hashes) != a["merkle_root"]:
            raise HTTPException(409, "Live prefix differs from anchor")
        return inclusion_proof(hashes, seq)
    except (KeyError, ValueError, TypeError):
        raise HTTPException(404, "Invalid anchor or sequence")

@router.get("/api/anchors/local-preview")
def preview():
    # A local snapshot is not an externally published commitment.
    try:
        return {"externally_anchored": False, "snapshot": make_anchor(get_db())}
    except ValueError:
        raise HTTPException(409, "Ledger sequence is invalid")
