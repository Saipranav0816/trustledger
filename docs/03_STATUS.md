# 03 — STATUS: what is happening now and where it stopped

> Handoff document 3 of 3. Updated after every stage (newest entry on top of the log).
> To continue the build: read `01_PLAN.md`, then `02_BUILD_STAGES.md`, then the "Next step" below.

## Current state
- **Current stage:** On hold before Stage 1, waiting for the team to say go.
- **Last updated:** Tue 8 Dec 2026, ~8:10 PM IST
- **Code location:** GitHub repo https://github.com/Saipranav0816/trustledger (branch `main`). Docs in `docs/`. The repo is public, so never commit `.env` or keys.
- **Next step:** repo created and docs committed. Start Stage 1 per `02_BUILD_STAGES.md` once the team says go.

## Stage checklist
| Stage | Status | Notes |
| --- | --- | --- |
| 1 Skeleton, DB, login, roles [P0] | Not started | Waiting for the team to say go |
| 2 Ledger + needs + approval [P0] | Not started | |
| 3 Razorpay test donations [P0] | Not started | Needs team's Razorpay Test Mode Key ID + Secret in `.env` |
| 4 Purchases and stock [P0] | Not started | |
| 5 Proof, OTP, closure + trail [P0] | Not started | |
| 6 P1 Wow | Not started | Red flags (incl. photo reuse), QR, dashboard, Impact alerts, daily anchor |
| 7 P2 Delight + P3 Polish | Not started | My Impact, concerns + Trust Score, signatures; then thank-you, admin 2FA |
| 8 Demo data, deploy, rehearse | Not started | |

## Open questions for the team
- Exact demo time on Thursday (assumed 10:00 AM IST).
- Team size (assumed 4).
- Razorpay Test Mode keys: create at dashboard.razorpay.com → Test Mode → API Keys, then put them in `.env`. Never commit them.

## Known issues
- None yet.

## Log
- **Tue 8 Dec, 8:10 PM IST** — Every feature given a tier (P0 core, P1 wow, P2 delight, P3 polish, stretch) and its own add-on folder switchable via `FEATURES`; core emits events and never imports add-ons; add-ons write core data only via `raise_flag()` (see PLAN §5a, §5b). Build still on hold.
- **Tue 8 Dec, 8:05 PM IST** — Team approved Impact Loop (I1–I4), technical trust features (T1–T5) and a stretch list. Added to the plan and stages; deploy moved to Stage 8. Build still on hold.
- **Tue 8 Dec, 7:58 PM IST** — GitHub repo Saipranav0816/trustledger created by the team; docs, README and .gitignore committed to main. Build still on hold until the team says go.
- **Tue 8 Dec, 7:55 PM IST** — Plan simplified to a 5-step workflow (Need → Approve → Donate → Deliver → Close). Three handoff docs created. Build on hold until the GitHub repo is set up.
