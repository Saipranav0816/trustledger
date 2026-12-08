# 03 — STATUS: what is happening now and where it stopped

> Handoff document 3 of 3. Updated after every stage (newest entry on top of the log).
> To continue the build: read `01_PLAN.md`, then `02_BUILD_STAGES.md`, then the "Next step" below.

## Current state
- **Current stage:** On hold before Stage 1. The team asked to set up the GitHub repo (in an account they will name) before any code is written.
- **Last updated:** Tue 8 Dec 2026, ~7:55 PM IST
- **Code location:** GitHub repo https://github.com/Saipranav0816/trustledger (branch `main`). Docs in `docs/`. The repo is public, so never commit `.env` or keys.
- **Next step:** repo created and docs committed. Start Stage 1 per `02_BUILD_STAGES.md` once the team says go.

## Stage checklist
| Stage | Status | Notes |
| --- | --- | --- |
| 1 Skeleton, DB, login, roles | Not started | Waiting for the team to say go |
| 2 Ledger + needs + approval | Not started | |
| 3 Razorpay test donations | Not started | Needs team's Razorpay Test Mode Key ID + Secret in `.env` |
| 4 Purchases and stock | Not started | |
| 5 Proof, OTP, closure | Not started | |
| 6 Red flags, trail, dashboard | Not started | |
| 7 Demo data, deploy, rehearse | Not started | |

## Open questions for the team
- Exact demo time on Thursday (assumed 10:00 AM IST).
- Team size (assumed 4).
- Razorpay Test Mode keys: create at dashboard.razorpay.com → Test Mode → API Keys, then put them in `.env`. Never commit them.

## Known issues
- None yet.

## Log
- **Tue 8 Dec, 7:58 PM IST** — GitHub repo Saipranav0816/trustledger created by the team; docs, README and .gitignore committed to main. Build still on hold until the team says go.
- **Tue 8 Dec, 7:55 PM IST** — Plan simplified to a 5-step workflow (Need → Approve → Donate → Deliver → Close). Three handoff docs created. Build on hold until the GitHub repo is set up.
