# Ledger anchors

One file per day, written by `scripts/anchor.py` and committed by the nightly GitHub Action
(`.github/workflows/anchor.yml`). Each file holds the Merkle root of every ledger entry hash up to
that day. Git history gives a public timestamp, so later rewrites of old entries can be proven.

Check them against the live database: `python -m scripts.anchor --check`.
