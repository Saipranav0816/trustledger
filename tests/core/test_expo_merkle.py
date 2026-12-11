import hashlib
import pytest
from verify import merkle_root, inclusion_proof, verify_proof

@pytest.mark.parametrize("n", [1, 2, 3, 5, 8, 17])
def test_inclusion_all_leaves(n):
    hashes = [hashlib.sha256(str(i).encode()).hexdigest() for i in range(n)]
    anchor = {"entries": n, "last_seq": n, "merkle_root": merkle_root(hashes)}
    for seq in range(1, n + 1):
        proof = inclusion_proof(hashes, seq)
        assert verify_proof(proof, anchor)
        assert not verify_proof({**proof, "leaf_hash": "f"*64}, anchor)
        assert not verify_proof({**proof, "siblings": proof["siblings"] + ["0"*64]}, anchor)
        assert not verify_proof(proof, {**anchor, "merkle_root": "0"*64})

def test_public_anchor_routes(client):
    assert client.get("/anchors").status_code == 200
    assert client.get("/api/anchors").status_code == 200
    assert client.get("/api/anchors/local-preview").json()["externally_anchored"] is False
    assert client.get("/api/anchors/not-an-anchor/proof/1").status_code == 404
