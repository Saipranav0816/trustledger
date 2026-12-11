"""Offline verification of TrustLedger's v1 SHA-256 Merkle inclusion proofs.
Usage: python verify.py proof.json trusted-anchor.json
The anchor MUST come from an independently trusted published copy, not the proof server.
Verifies inclusion of a hash, not the truth of the real-world event or delivery.
Uses Python's standard library only.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HEX = re.compile(r"[0-9a-f]{64}\Z")

def digest_ok(value):
    return isinstance(value, str) and bool(HEX.fullmatch(value))

def pair_hash(left, right):
    return hashlib.sha256((left + right).encode("ascii")).hexdigest()

def merkle_root(hashes):
    level = list(hashes)
    if not all(digest_ok(h) for h in level):
        raise ValueError("Invalid leaf hash")
    if not level:
        return "0" * 64
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [pair_hash(level[i], level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]

def inclusion_proof(hashes, seq):
    level = list(hashes)
    if type(seq) is not int or not 1 <= seq <= len(level):
        raise ValueError("Sequence not in snapshot")
    if not all(digest_ok(h) for h in level):
        raise ValueError("Invalid leaf hash")
    result = {"version": 1, "seq": seq, "entries": len(level), "leaf_hash": level[seq - 1], "siblings": []}
    i = seq - 1
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        result["siblings"].append(level[i ^ 1])
        level = [pair_hash(level[j], level[j + 1]) for j in range(0, len(level), 2)]
        i //= 2
    return result

def verify_proof(proof, anchor):
    try:
        n, seq = proof["entries"], proof["seq"]
        if proof["version"] != 1 or type(n) is not int or type(seq) is not int:
            return False
        if n != anchor["entries"] or n != anchor["last_seq"] or not 1 <= seq <= n:
            return False
        h, root = proof["leaf_hash"], anchor["merkle_root"]
        siblings = proof["siblings"]
        if not digest_ok(h) or not digest_ok(root) or not isinstance(siblings, list):
            return False
        i, width, k = seq - 1, n, 0
        while width > 1:
            sibling = siblings[k]
            if not digest_ok(sibling):
                return False
            if width % 2 and i == width - 1 and sibling != h:
                return False
            h = pair_hash(sibling, h) if i % 2 else pair_hash(h, sibling)
            i //= 2
            width = (width + 1) // 2
            k += 1
        return k == len(siblings) and h == root
    except (KeyError, TypeError, IndexError, ValueError):
        return False

def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        proof, anchor = [json.loads(Path(p).read_text()) for p in argv]
    except (OSError, ValueError) as exc:
        print("Cannot read input:", exc)
        return 2
    ok = verify_proof(proof, anchor)
    print("PASS: leaf hash included in supplied trusted anchor" if ok else "FAIL: proof does not match supplied anchor")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
