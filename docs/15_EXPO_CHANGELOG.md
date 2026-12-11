# EXPO final development log
Branch: expo-final, based on xpo-final 37dc7e480c546d873bc91bbdbc3e7e669f1890eb.
## Batch 1: foundation (initial increment)
- Deterministic EXIF fixture, explicit sequence continuity, HTTPS cookie configuration, production startup guard, Mongo-backed login throttle, strict origin validation for unsafe browser requests, optional dedicated signing encryption key.
- The origin guard is CSRF defense in depth, not a synchronizer-token implementation. Full token coverage, file validation, privacy and camera workflows remain pending.
- Production mode requires persistent MongoDB, a strong JWT secret and HTTPS BASE_URL. Configure the new Render service with its own database. Do not rotate signing keys without migration. No cloud settings changed.
- CI targets expo-final; tests not yet verified. Antigravity report not received.

## Batch 2: cryptographic accountability (initial increment)
- Standalone stdlib verify.py, canonical v1 hash-only Merkle inclusion proofs, public anchor dashboard and proof API, no raw data added to public endpoints.
- Anchor generation refuses ephemeral, empty or locally invalid ledgers; snapshot filenames preserve separate commitments; missing DB secret fails the workflow explicitly.
- Published external anchors still require a separately configured persistent database and an authorized publisher on a default branch or external scheduler. No anchor publication or default branch change has occurred.
- Proofs verify a hash against a separately trusted anchor; not raw event content, delivery truth, or publisher identity. Full ledger export/privacy review and independent anchoring remain pending.
- Added unit and route tests; CI results pending.
