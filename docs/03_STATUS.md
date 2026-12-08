# 03 — STATUS: what is happening now and where it stopped

> Handoff document 3 of 3. Updated after every stage (newest entry on top of the log).
> To continue the build: read `01_PLAN.md`, then `02_BUILD_STAGES.md`, then the "Next step" below.

## Current state
- **Current stage:** Stages 1–4 done. Next: Stage 5 (proof, OTP, closure, trail page).
- **Last updated:** Tue 8 Dec 2026, ~9:35 PM IST
- **Code location:** GitHub repo https://github.com/Saipranav0816/trustledger, working branch `claude/project-thread-m75ra5` (merge to `main` when the team is happy). The repo is public, so never commit `.env` or keys.
- **How to run:** see "How to run (as built)" at the top of `02_BUILD_STAGES.md`.
- **Next step:** Stage 5 per `02_BUILD_STAGES.md`.

## Stage checklist
| Stage | Status | Notes |
| --- | --- | --- |
| 1 Skeleton, DB, login, roles [P0] | **Done** | 7 tests pass. Donor gets 403 on /admin |
| 2 Ledger + needs + approval [P0] | **Done** | Tamper test works (edit cap in DB → Verify red at #2) |
| 3 Razorpay test donations [P0] | **Done** (tested with a fake Razorpay in unit tests) | Real checkout needs the team's Test Mode Key ID + Secret in `.env` |
| 4 Purchases and stock [P0] | **Done** | Overspend and negative stock blocked |
| 5 Proof, OTP, closure + trail [P0] | Not started | |
| 6 P1 Wow | Not started | Red flags (incl. photo reuse), QR, dashboard, Impact alerts, daily anchor |
| 7 P2 Delight + P3 Polish | Not started | My Impact, concerns + Trust Score, signatures; then thank-you, admin 2FA |
| 8 Demo data, deploy, rehearse | Not started | |

## Open questions for the team
- Exact demo time on Thursday (assumed 10:00 AM IST).
- Team size (assumed 4).
- Razorpay Test Mode keys: create at dashboard.razorpay.com → Test Mode → API Keys, then put them in `.env`. Never commit them.

## Known issues
- Live Razorpay checkout not yet run end to end (waiting for the team's test keys). Unit tests cover order, cap and signature logic.
- With the default in-memory DB (`mongomock://`), data resets when the server restarts. Use a real MongoDB for the demo.

## Log
- **Tue 8 Dec, 9:35 PM IST** — Stage 4 built: record purchase with invoice upload (SHA-256 on ledger), stock batches in/out, overspend and negative stock blocked, Verify also checks stock balances. Tests: 30 passed.
- **Tue 8 Dec, 9:15 PM IST** — Stage 3 built: Razorpay test-mode donations with cap check, signature check, receipt page, My donations. GPS rounded to ~1 km on public pages (testing thread finding). Tests: 23 passed. Live checkout not yet tried with real test keys.
- **Tue 8 Dec, 8:55 PM IST** — Stage 2 built: hash-chained ledger with Verify page (also catches direct DB edits), post a need, admin approve with cap / reject, separation of duties, public needs and case pages with masked beneficiary. Login now returns to the page you asked for (`next`). Tests: 16 passed.
- **Tue 8 Dec, 8:35 PM IST** — Stage 1 built: FastAPI skeleton, config, Mongo/mongomock, event bus, feature loader, login/register/logout with JWT cookie and roles, black-and-white base pages, privacy masking helpers, demo users seeded on startup. Tests: `python -m pytest -q` → 7 passed.
- **Tue 8 Dec, 8:10 PM IST** — Every feature given a tier (P0 core, P1 wow, P2 delight, P3 polish, stretch) and its own add-on folder switchable via `FEATURES`; core emits events and never imports add-ons; add-ons write core data only via `raise_flag()` (see PLAN §5a, §5b). Build still on hold.
- **Tue 8 Dec, 8:05 PM IST** — Team approved Impact Loop (I1–I4), technical trust features (T1–T5) and a stretch list. Added to the plan and stages; deploy moved to Stage 8. Build still on hold.
- **Tue 8 Dec, 7:58 PM IST** — GitHub repo Saipranav0816/trustledger created by the team; docs, README and .gitignore committed to main. Build still on hold until the team says go.
- **Tue 8 Dec, 7:55 PM IST** — Plan simplified to a 5-step workflow (Need → Approve → Donate → Deliver → Close). Three handoff docs created. Build on hold until the GitHub repo is set up.
