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

## Batch 3: NGO intelligence
- Public NGO Trust Index compares application records with four fictional generated case datasets using benchmark-v1; original /trust unchanged. Confidence is a separate heuristic, and fictional/unverified profiles are never ranked as verified or offered for donations. Scoring policy uses 40/20/20/20 operational factors, normalizes flag/concern burden by case count, and shows integrity separately. Not certification, not multi-tenancy.
- Admin risk review combines exact graph leads and open flag types with deduplication and explicit scope limits; not an ML probability or an accusation.
- Tests added; verification pending.

## Batch 4: AI auditor
- Admin-only /admin/ai-auditor, local lexical retrieval of six curated policies, Gemini function calling (maximum three model turns, four calls per turn, four allowed read-only tools, fixed case scope). Actual tool results shown separately. No financial write tool. Fallback is explicitly deterministic, not agentic AI. API key/model availability and live behavior remain unverified; question and minimized evidence go to Gemini if configured. Do not enter personal data. Tests use a fake model response; no API calls during tests.

## Batch 5: simulated emergency desk
- Admin emergency alert references an already-approved funding-eligible case, matches a fictional official incident record, stores validated private image evidence and its SHA-256, and requires a different admin to review and authorize. Enabled only with DEMO_TOOLS and PAYMENT_MODE=demo. Existing fund service enforces pool and case caps; open flags hold emergency allocation. Single attempt claim prevents double-click replay; uncertain outcomes stop for reconciliation. Partial releases are labelled. No real government verification, bank transfer or separate platform role. No changes to existing fund service transaction semantics. Tests cover dual control and empty pool; successful allocation and failure recovery need further verification.

## Batch 6: offline field intake
- Dedicated service-worker-cached static PWA shell; IndexedDB drafts and optional photo, device GPS or manual coordinates, consent, owner-bound queue, reconnect/manual foreground sync. No authenticated pages or API responses cached. Browser storage is not app-encrypted, can be evicted, and requires a trusted prepared device; no offline approval/OTP/financial operations.
- Authenticated sync uses normal NeedIn validation and case.create, deterministic per-owner UUID-derived ObjectId plus payload digest, replay detection and ledger confirmation. Offline intake stays pending even if optional auto-approval is enabled. Private intake photo is separate from delivery evidence. Missing ledger/photo triggers reconciliation rather than duplicate creation.
- Foreground sync only; background synchronization, browser compatibility, offline delivery-proof and offline disaster drafts are not implemented. Live camera hints are not tamper-resistant capture attestation. Browser behavior and route tests still require verification.

## Follow-up hardening
- Corrected EXIF second-precision boundary condition that can cause intermittent false stale-photo warnings, and improved the notification regression assertion.
- Image format, decode and dimensions checked before storage; PDFs receive basic structural signature checks only, not malware scanning. PDF downloads staff-only and attachment; original offline intake route cannot be bypassed through generic uploads. Public ledger API and page allowlist fields and mask error details; complete privacy audit of all older public views remains pending.
- Added live camera capture option with explicit client-reported source; cannot guarantee physical camera provenance. Existing capture picker remains available. Browser checks pending.
- CSRF defense currently strict same-origin Origin/Referer checking; explicit synchronizer tokens remain pending. Atlas, real published anchors and deployment secrets require configuration. All six batches have initial implementations, but do not represent production certification.
