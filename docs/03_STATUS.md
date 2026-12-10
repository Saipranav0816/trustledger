# 03 — STATUS: what is happening now and where it stopped

> Handoff document 3 of 3. Updated after every stage (newest entry on top of the log).
> To continue the build: read `01_PLAN.md`, then `02_BUILD_STAGES.md`, then the "Next step" below. `04_MOCKS_AND_CONFIG.md` lists what is mock and how to make it real. `05_DEMO_SCRIPT.md` is the judge demo.

## Current state
- **Internal testing DONE (Wed 9 Dec, ~9:45 PM IST): 108/108 automated tests and 63/63 end-to-end checks pass.** One real bug was fixed (the General Fund share alert). Report: `09_INTERNAL_TEST_REPORT.md`. Next: user-perspective walkthrough on the live site by Antigravity (`10_ANTIGRAVITY_PROMPT.md`).
- **Built on 9 Dec, now covered by the internal tests above:**
  - Stage 10: the team's 7 ideas
  - Stage 11: new look and tracker roads
  - Stage 12: deploy prep for Render + Atlas
  - Stage 13: General Fund
  - Stage 14: livelier look
  - Stage 15: money saved, and leftover money moving to the General Fund at close
- **Last updated:** Thu 10 Dec 2026, ~12:30 AM IST (Stage 17: website review fixes, realistic demo data, Trust Score rework)
- **Next step:**
  1. Antigravity runs the user-perspective walkthrough and a recorded demo on the live site, using `10_ANTIGRAVITY_PROMPT.md`.
  2. Send the bugs it finds to the build thread.
  3. Rehearse with `05_DEMO_SCRIPT.md`.
  4. Merge the branch into `main`.
  To re-run the internal tests: `python -m pytest -q`, then `python tests/e2e_internal_check.py`.
- **Gemini second opinion on prices:** BUILT 10 Dec (add-on `aiprice`). It shows only after `GEMINI_API_KEY` is added in Render. The fair-price list is still a labelled sample snapshot: refresh it with `scripts/refresh_prices.py`.
- **Deploy:** Render free + Atlas free, following `07_DEPLOY_GUIDE.md`. Render auto-deploys every push to the branch.
- **Code location:** GitHub repo https://github.com/Saipranav0816/trustledger, working branch `claude/project-thread-m75ra5` (merge to `main` when the team is happy). The repo is public, so never commit `.env` or keys.
- **How to run:** see "How to run (as built)" at the top of `02_BUILD_STAGES.md`. Manual test guide: `08_TEST_GUIDE.md` (the same file as the project's `testing/HOW_TO_TEST.md`).
- **Mock vs real setup:** every demo stand-in (demo payment gateway, simulated SMS, in-memory DB, demo accounts, sample prices...) and the `.env` settings that replace it are listed in [`04_MOCKS_AND_CONFIG.md`](04_MOCKS_AND_CONFIG.md).
- **Rules for add-ons:** they go in `app/features/<name>/` with `register(app)`; use `events.on`, `register_slot`, `register_nav`, `add_template_dir`, `raise_flag`. Core never imports add-ons.

## Stage checklist
| Stage | Status | Notes |
| --- | --- | --- |
| 1 Skeleton, DB, login, roles [P0] | **Done** | 7 tests pass. Donor gets 403 on /admin |
| 2 Ledger + needs + approval [P0] | **Done** | Tamper test works (edit cap in DB → Verify red at #2) |
| 3 Razorpay test donations [P0] | **Done** | No Razorpay keys (team has no PAN): built-in demo gateway used automatically; Razorpay path kept for when keys exist |
| 4 Purchases and stock [P0] | **Done** | Overspend and negative stock blocked |
| 5 Proof, OTP, closure + trail [P0] | **Done** | Full flow PENDING → VERIFIED & CLOSED works; 41 tests pass |
| 5b Proof without phone + lighter admin | **Done** | Witness OTP, paper slip + yellow flag, 1-in-10 spot checks, Today inbox, traffic lights, close-all-clean, bulk approve, auto-approve (off by default). 54 tests pass |
| 6 P1 Wow | **Done** | Red flags (incl. photo reuse), QR, dashboard, Impact alerts, daily anchor; 66 tests pass |
| 7 P2 Delight + P3 Polish | **Done** | My Impact + card, concerns + Trust Score, signatures, thank-you, admin 2FA (off by default); 75 tests pass |
| 8 Demo data, deploy, rehearse | **Done (code)** | Demo data with 2 planted frauds, tamper-demo page, offline CSS, render.yaml, demo script. Deploy + video + rehearsal are for the team |
| 11 New look + tracker roads | **Done** (internal tests pass 9 Dec) | Warm theme, phone bottom tabs, clearer pages; tracker follows roads via free OSRM (cached) |
| 12 Deploy prep (Render + Atlas) | **Done** (internal tests pass 9 Dec) | Uploads stored in MongoDB (`FILE_STORE`), `MONGO_URI` alias, render.yaml auto-deploy from branch, `07_DEPLOY_GUIDE.md` + demo-morning checklist |
| 13 General Fund (give where it's needed most) | **Done** (internal tests pass 9 Dec) | `/give`, admin `/admin/fund`, shares locked to needs, red in Today after 3 days, pool on dashboard |
| 14 Livelier look | **Done** (internal tests pass 9 Dec) | Kolam backgrounds, SVG illustrations, gentle motion (`life.css`, `life.js`, `_art.html`), reduce-motion safe |
| 15 Money saved + leftover to fund | **Done** (internal tests pass 9 Dec) | `savings` add-on; leftover at close moves to the General Fund |
| 10 Team ideas (P4) | **Done** (internal tests pass 9 Dec) | voice, catalog, fairprice, livewall, tracker, whatsapp, tax80g add-ons. Tests written, not run (by request) |

## Open questions for the team
- Exact demo time on Thursday (assumed 10:00 AM IST).
- Team size (assumed 4).
- Razorpay: not available to the team (needs PAN). Demo gateway in use. If keys are ever obtained, put them in `.env`; never commit them.

## Known issues
- Stage 10 add-ons have not been run or tested yet (by the team's choice). Expect small fixes when testing.
- Voice entry needs Chrome or Edge with internet (browser speech service). Typing in the same box works everywhere.
- Fair-price numbers are a labelled sample snapshot, not live government data.
- Live Wall: judges' phones must reach the server. Use a deployed URL, or set `BASE_URL` to the laptop's Wi-Fi address on the same network.
- Map tiles (OpenStreetMap) need internet; everything else works offline.
- Payments run on the built-in demo gateway (no Razorpay keys; Razorpay needs a PAN). Live Razorpay checkout never run end to end; unit tests cover its order, cap and signature logic.
- With the default in-memory DB (`mongomock://`), data resets when the server restarts. Use a real MongoDB for the demo.

## Log
- **Thu 10 Dec, ~12:15 PM IST** — The team saw new needs missing from admin Today on the live site. The code works (checked by posting as coordinator, then Today shows it). The live site uses the in-memory DB, so a sleep or restart, or more than one worker process, gives a different copy of the data. `/health` now shows `worker` (process id), `started`, `workers_setting` and `needs`. `render.yaml` pins `--workers 1` and `WEB_CONCURRENCY=1`.
- **Thu 10 Dec, ~11:40 AM IST** — `05_DEMO_SCRIPT.md` rewritten as the final run sheet for the live site (mongomock: restart = fresh data). It has a pre-demo checklist, who sits where, 10 timed steps including Gemini and the tamper demo, and a what-to-do-if table.
- **Thu 10 Dec, ~11:20 AM IST** — Gemini answered 429 ("free limit") on a brand-new key: that model or its Search tool has no free quota on the key. `aiprice` now tries each model with Search, then without it, then the next model (at most 8 calls), and shows Google's own error text. Feature tests 5/5.
- **Thu 10 Dec, ~11 AM IST** — Gemini gave a 404 on the live site because `gemini-2.5-flash-lite` is not available to the team's key. `aiprice` now tries backup models, then asks Google which models the key can use, and remembers the one that answers. `/aiprice/status?check=1` lists them. Feature tests 5/5.
- **Thu 10 Dec, ~9:30 AM IST** — Team approved the Gemini option. Built the `aiprice` add-on: an "Ask Gemini for a second opinion" button under the fair-price check, using free `gemini-2.5-flash-lite` grounded in Google Search. It falls back to no Search if the model refuses, has polite errors and a 1-hour cache, is labelled as an AI estimate, makes no flags and writes no data, and is hidden without a key. `/health` now shows the live commit. Tests: only this feature (`tests/features/test_aiprice.py` + fair price), 6/6 pass.
- **Thu 10 Dec, ~8 AM IST** — Added `13_ARCHITECTURE_EXPLAINED.md` (teaching guide: layers, request flow, ledger, plug-ins, security, deploy, cheat sheet).
- **Thu 10 Dec, ~8 AM IST** — Added `12_LITERATURE_SURVEY.md`: existing systems (crowdfunding, aggregators, NGO Darpan, ERP, blockchain, pay-on-outcome, papers 1–5) vs what TrustLedger does differently, plus a paragraph for the report and the sources.
- **Thu 10 Dec, ~5:45 AM IST** — Added `11_EXPLAIN_AND_QA.md`: the pitch, the ideal case in 5 steps using the demo needs, what to stress and what to be honest about, a speaker split, and 22 likely technical questions with answers.
- **Thu 10 Dec, ~12:30 AM IST** — Stage 17 (see `02_BUILD_STAGES.md`): fixed the website review findings (commas, plurals, flag names in words, privacy, labels, map legend), realistic demo photos/bills on a 3-week timeline, and the Trust Score reworked for donors and NGOs. Per the team's new rule, only the related tests were run: 102 unit tests and 63/63 end-to-end checks pass. Fixed during testing: the demo bill image was empty. **Online: drop the Atlas `trustledger` database once more so the new demo data loads.**
- **Wed 9 Dec, ~11:45 PM IST** — Team asked for (1) a ledger a normal person understands and (2) only the demo's needs in the data. The ledger page is now "The public record book": plain-language cards (`app/core/ledger/plain.py`), staff shown by role, filters, hashes under "Technical details", and the Verify result in plain words. Demo data trimmed from 9 needs to 6 and renumbered (TL-0001 to TL-0006, see `02_BUILD_STAGES.md`, last section). Demo script, test guide and Antigravity prompt updated. Re-tested: 108/108 pytest, 63/63 end-to-end. **The online site needs its Atlas database dropped once to load the new 6-need demo data.**
- **Wed 9 Dec, ~9:45 PM IST** — Internal tests run at the team's request: 108/108 pytest, 63/63 end-to-end checks. Fixed one real bug (the General Fund share alert used the wrong message) and updated 7 out-of-date tests (wording from before the new look, a date-dependent photo stamp, and the new leftover alert). Added `tests/e2e_internal_check.py`, `09_INTERNAL_TEST_REPORT.md` and `10_ANTIGRAVITY_PROMPT.md`.
- **Wed 9 Dec, ~9:10 PM IST** — Docs check before the team pulls the repo into another tool to run all tests. The manual test guide is now also in the repo as `docs/08_TEST_GUIDE.md`. Current state and next steps rewritten.
- **Wed 9 Dec, ~5:30 PM IST** — Team chose: leftover money at close moves to the General Fund. Built `fund.move_leftover()` (called from close), `leftover_moves`, ledger `fund.leftover_moved`, a donor alert, verify support, and a line in the savings panel. Demo: TL-0001 closes ₹300 under plan, so the fund starts at ₹3,300. Not tested (team rule).
- **Wed 9 Dec, ~5:20 PM IST** — Team asked to show money saved. New `savings` add-on (see Stage 15). Demo bills for TL-0001 and TL-0003 are now under plan. Team asked about Gemini for live prices: the free tier has no Google-Search grounding on current models, so the recommendation is a government price refresh plus an optional, labelled Gemini "second opinion" (waiting for the team's go). Open: where leftover money goes at close.
- **Wed 9 Dec, ~5:40 PM IST** — Team asked for a less plain look with colour, pictures and motion. Added `life.css`, `life.js` and the `_art.html` SVG illustrations (hero scene with a travelling coin, hands-and-heart, kolam motifs, empty basket), warm page-header bands, a patterned background with drifting light, reveal on scroll, count-up numbers, progress fill, and button shine and ripple. Everything respects reduce-motion. See `06_DESIGN_PLAN.md` §12. Checked by screenshots only (no test suite).
- **Wed 9 Dec, ~5:15 PM IST** — Team asked for donations without picking a need, with the admin deciding. Built the General Fund (Stage 13, see `02_BUILD_STAGES.md`): donors use "Give where it's needed most" (`/give`), and admins share the pool from `/admin/fund` (oldest gifts first, within caps, never to their own need). Each share is a normal locked gift on the need, so the trail, tracker, alerts and caps work unchanged. `verify()` checks the shares against each gift. Money waiting more than `FUND_IDLE_DAYS` turns red in Today. The dashboard shows the pool. Syntax-checked only; `tests/core/test_fund.py` written, not run (team rule).
- **Wed 9 Dec, ~12:25 PM IST** — Deploy prep (team chose Render free + Atlas free; Vercel not used because the app is a long-running Python server). Uploads (photos, bills, public EXIF-free copies) are now saved in the MongoDB collection `file_blobs` when a real database is used (`FILE_STORE=auto|db|disk`), because Render's free disk is wiped on restart. `/uploads/...` and the photo-reuse check read from there, with a fallback to the old folder. `MONGO_URI` is accepted as another name for `MONGO_URL`. `render.yaml` pins the branch with auto-deploy. Seeding was already non-destructive (demo data loads only when there are no needs). New `docs/07_DEPLOY_GUIDE.md`: Atlas + Render click by click, keep-awake with UptimeRobot (scheduled GitHub Actions run only from `main`), demo-morning checklist. Not tested (team rule).
- **Wed 9 Dec, 12:40 PM IST** — Team approved the design and asked for a clearer format. Built the new look (`app/static/theme.css`, new `base.html` with phone bottom tabs, rewritten home / needs / need page / login / payment / receipt / Today / post need / Live Wall, eyebrow + one-line explanation on every other page). Rupee tracker now follows real roads (free OSRM, cached in `route_cache` or bundled via `scripts/fetch_routes.py`; straight dashed fallback). Page screenshots were taken to check the look (no test suite run, per the team rule). Note: this cloud sandbox cannot reach OSRM, so routes are fetched the first time the app runs with internet.
- **Wed 9 Dec, 11:35 AM IST** — Team asked for a warm, clean, phone-friendly frontend before deploying. Wrote `docs/06_DESIGN_PLAN.md` (palette with contrast checks, fonts, 8 px spacing, buttons, phone bottom tabs, page-by-page layouts) and a static preview in `docs/design/` (home, need page, Today, rupee tracker, Live Wall, parts). App not restyled yet: waiting for approval. Deploy paused.
- **Wed 9 Dec, 11:10 AM IST** — Docs updated for Stage 10: plan (features F1–F7, priorities, isolation, and "An ideal case, end to end" in §9), build guide (Stage 10 as built), mocks doc (price snapshot, speech service, NGO/80G sample numbers, guest donors, Live Wall URL), demo script (Live Wall, voice, tracker), and the test guide.
- **Wed 9 Dec, 10:53–11:00 AM IST** — Stage 10 built (team's own ideas, approved 10:49 AM): voice need entry (kn/hi/en), addable village items with one-time approval in Today, fair-price check (offline snapshot, yellow flags at +20%), Live Wall, rupee tracker map, WhatsApp share, 80G receipts + yearly statement CSV (10BD layout; now Form No. 113). Small core plug points: `need_form` and `trail_top` slots, `register_inbox()`. Tests written, **not run** (team rule since 9 Dec morning).
- **Tue 8 Dec, 11:05 PM IST** — Corrected the log times (earlier entries were stamped too late; times now match the git commits). Removed "daily seal" from the Later list (the nightly anchor already does it).
- **Tue 8 Dec, 10:51 PM IST** — Demo fix from testing: TL-0005 (delivered live on stage) is seeded at the venue (`DEMO_SITE_LAT/LNG`, default RNSIT Bengaluru) so a venue photo is not flagged far away; demo script gives a safe sample phone for the live new need.
- **Tue 8 Dec, 10:47 PM IST** — Fixes from Stage 7 testing: signatures page flags staff entries with a missing signature; Trust Score skips parts with no data and says "not enough data yet" on a fresh install. Tests: 78 passed.
- **Tue 8 Dec, 10:44 PM IST** — Stage 8 built: demo data loaded at startup (9 needs, 2 planted frauds), admin Tamper demo page, offline Tailwind + Leaflet, render.yaml, README, 05_DEMO_SCRIPT.md.
- **Tue 8 Dec, 10:38 PM IST** — Stage 7 built: My Impact page + share card, Raise a Concern + public answers, NGO Trust Score, Ed25519 staff signatures, beneficiary thank-you, admin 2FA (off by default). Stage 6 test notes fixed (EXIF time as IST, dashboard labels). Tests: 75 passed.
- **Tue 8 Dec, 10:28 PM IST** — Team lifted the hold. Stage 6 built (from the saved draft, updated for 5b): red-flag rules, QR on receipt, public dashboard + map, donor alerts (bell + optional Gmail), nightly ledger anchor script + GitHub Action. Add-ons ON by default. Tests: 66 passed.
- **Tue 8 Dec, 10:24 PM IST** — Added `docs/04_MOCKS_AND_CONFIG.md` (every mock/demo stand-in, where it is in the code, how to switch to real, which `.env` variables). SMS sending moved into one function `send_sms()` so a real provider can be dropped in.
- **Tue 8 Dec, 9:55 PM IST** — Stage 5b (team asked): proof ladder for beneficiaries without phones (village witness code, paper slip with yellow LOW_PROOF flag), random 1-in-10 spot checks, admin "Today" inbox with traffic-light checks, one-click close, "Close all clean", bulk approve, pre-filled purchase, optional auto-approve under ₹5,000 with 24 h undo. Verify now checks the latest recorded value per fact. Tests: 54 passed. Stage 6 still on hold.
- **Tue 8 Dec, 9:06 PM IST** — Stage 3 fix: built-in demo payment gateway (labelled "no real money") used when Razorpay keys are missing, same signature/cap/ledger/receipt path. Tests: 46 passed. Still paused before Stage 6 for user testing.
- **Tue 8 Dec, 8:39 PM IST** — Fixes from the testing thread: delivery/invoice photos now shown publicly only as EXIF-stripped copies (originals staff-only); send-back reason shown to the coordinator. 43 core tests pass. **Paused after Stage 5 for user testing** at the team's request.
- **Tue 8 Dec, 8:28 PM IST** — Stage 5 built: delivery photo with EXIF/browser GPS, beneficiary OTP via simulated SMS inbox, auto PROOF SUBMITTED, admin review with Verify & close / Send back, red-flag `raise_flag()` + resolve with note, closure blocked by open flags, public follow-my-rupee trail page. P0 core is complete. Tests: 41 passed.
- **Tue 8 Dec, 8:22 PM IST** — Stage 4 built: record purchase with invoice upload (SHA-256 on ledger), stock batches in/out, overspend and negative stock blocked, Verify also checks stock balances. Tests: 30 passed.
- **Tue 8 Dec, 8:19 PM IST** — Stage 3 built: Razorpay test-mode donations with cap check, signature check, receipt page, My donations. GPS rounded to ~1 km on public pages (testing thread finding). Tests: 23 passed. Live checkout not yet tried with real test keys.
- **Tue 8 Dec, 8:16 PM IST** — Stage 2 built: hash-chained ledger with Verify page (also catches direct DB edits), post a need, admin approve with cap / reject, separation of duties, public needs and case pages with masked beneficiary. Login now returns to the page you asked for (`next`). Tests: 16 passed.
- **Tue 8 Dec, 8:12 PM IST** — Stage 1 built: FastAPI skeleton, config, Mongo/mongomock, event bus, feature loader, login/register/logout with JWT cookie and roles, black-and-white base pages, privacy masking helpers, demo users seeded on startup. Tests: `python -m pytest -q` → 7 passed.
- **Tue 8 Dec, 8:10 PM IST** — Every feature given a tier (P0 core, P1 wow, P2 delight, P3 polish, stretch) and its own add-on folder switchable via `FEATURES`; core emits events and never imports add-ons; add-ons write core data only via `raise_flag()` (see PLAN §5a, §5b). Build still on hold.
- **Tue 8 Dec, 8:05 PM IST** — Team approved Impact Loop (I1–I4), technical trust features (T1–T5) and a stretch list. Added to the plan and stages; deploy moved to Stage 8. Build still on hold.
- **Tue 8 Dec, 7:58 PM IST** — GitHub repo Saipranav0816/trustledger created by the team; docs, README and .gitignore committed to main. Build still on hold until the team says go.
- **Tue 8 Dec, 7:55 PM IST** — Plan simplified to a 5-step workflow (Need → Approve → Donate → Deliver → Close). Three handoff docs created. Build on hold until the GitHub repo is set up.
