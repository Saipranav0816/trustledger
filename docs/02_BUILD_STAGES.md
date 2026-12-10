# 02 — BUILD STAGES: how each stage is built

> Handoff document 2 of 3. Read `01_PLAN.md` first for context.
> Build stages strictly in order. Each stage ends with a **Done when** check. Do not start a stage until the previous one passes.
> After every stage, update `03_STATUS.md`.

## How to run (as built)

```bash
git clone https://github.com/Saipranav0816/trustledger && cd trustledger
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then edit .env (Razorpay test keys etc.)
uvicorn app.main:app --reload   # open http://localhost:8000
python -m pytest -q             # run all tests (uses in-memory mongomock)
```

- `MONGO_URL=mongomock://localhost` (default) runs with an in-memory DB: no MongoDB install needed, data resets on restart. For a real DB set `MONGO_URL=mongodb://localhost:27017` or an Atlas M0 URL.
- With `AUTO_SEED=true` the demo users are created on startup. Manual: `python -m scripts.seed`.
- Demo logins (password `demo1234`): `admin@demo.org`, `admin2@demo.org` (second admin, so separation of duties can be shown), `coord@demo.org`, `donor@demo.org`.

## Folder layout (target)

Core and features are separated so nothing cascades (rules in `01_PLAN.md` §5b).

```
trustledger/
├── docs/                         01_PLAN.md, 02_BUILD_STAGES.md, 03_STATUS.md
├── app/
│   ├── main.py                   creates app, mounts core routers, then loads enabled features
│   ├── config.py                 .env settings incl. FEATURES list
│   ├── db.py                     pymongo client (mongomock for tests)
│   ├── events.py                 emit() / on(); listeners wrapped in try/except
│   ├── flags.py                  raise_flag() — the only way add-ons write core data
│   ├── core/                     P0 only. Never imports app.features
│   │   ├── auth/  cases/  donations/  inventory/  proofs/  ledger/  trail/  privacy/
│   │   │          (each: router.py, service.py, models.py)
│   │   └── templates/            base.html with feature slots
│   └── features/                 one folder per add-on; may import core, never each other
│       ├── __init__.py           loads features listed in FEATURES
│       ├── redflags/  qr/  dashboard/  notify/          (P1)
│       ├── myimpact/  concerns/  trust/  signatures/    (P2)
│       └── thanks/  twofa/                              (P3)
│                                 (each: __init__.py register(), router.py, service.py, listeners.py, templates/)
├── uploads/                      gitignored
├── scripts/                      seed.py, anchor.py
├── .github/workflows/anchor.yml  nightly anchor (T1)
├── tests/core/  tests/features/<name>/
├── requirements.txt  .env.example  README.md
```

**Stage rule:** stages 1 to 5 touch only `app/core`, `events.py`, `flags.py`. Stages 6 and later add folders under `app/features/` and must not edit core files, except to emit a new event already listed in `01_PLAN.md` §5b.

## Conventions
- Every state change goes through `services/`; routers never write to Mongo directly except reads.
- Every write that matters calls `ledger.append(event, ref_id, payload, actor)`.
- Money is stored as integer **rupees** in the app, converted to paise only for Razorpay.
- Times in UTC ISO strings; shown in IST in templates.
- Pages: black text on white, `font-mono` for IDs and hashes, one accent: red for flags/broken chain, green for verified.
- Demo logins (seeded): `admin@demo.org`, `coord@demo.org`, `donor@demo.org`, password `demo1234`.

---

## Stage 1 — Skeleton, database, login, roles  [P0]
**Build**
- `requirements.txt`: fastapi, uvicorn[standard], pymongo, pydantic-settings, python-jose[cryptography], bcrypt, python-multipart, jinja2, razorpay, qrcode[pil], pillow, mongomock, pytest, httpx, pyotp, cryptography, imagehash.
- `config.py`, `db.py` (if `MONGO_URL` is `mongomock://` use mongomock for tests/offline).
- `security.py`: hash/verify password, JWT in HttpOnly cookie `tl_token`, `current_user`, `require_role(*roles)`.
- Routes: `GET/POST /login`, `GET /logout`, `GET/POST /register` (donor self-register only; coordinators/admins are seeded).
- `base.html` with nav that changes per role.
- `scripts/seed.py` creates the 3 demo users.
- `events.py` (empty registry, handlers wrapped in try/except) and the `FEATURES` loader, so add-ons can plug in later. Login leaves an optional extra-step hook for 2FA.
**Done when:** `uvicorn app.main:app` runs, login works for all 3 users, a donor gets 403 on `/admin`.

**As built (Stage 1, done Tue 8 Dec)**
- `app/config.py` (pydantic-settings, reads `.env`), `app/db.py` (`get_db()`, mongomock if URL starts with `mongomock://`, `ensure_indexes()`), `app/events.py` (`emit`/`on`, fixed event names, errors saved to `feature_errors`).
- `app/core/auth/`: `security.py` (bcrypt, JWT cookie `tl_token`, `require_role()`, `post_login_hooks` list for the 2FA add-on), `service.py` (create user, authenticate, seed demo users), `router.py` (`/login`, `/logout`, `/register` donors only).
- `app/core/web.py`: Jinja2 setup, `render()`, filters `mask_name`, `mask_phone`, `ist`, `rupees`; plug-in points `register_nav()` and `register_slot()` so add-ons add links/blocks without editing core templates.
- `app/core/privacy/` (T5): `mask_name("Ramesh Kumar")` → `R*** K***`, `mask_phone` → `98******21`.
- `app/features/__init__.py`: `load_features(app, names)` imports `app.features.<name>` and calls `register(app)`; failures are logged and skipped.
- `app/main.py`: middleware puts the logged-in user on `request.state.user`; not logged in → redirect to `/login`; HTTP errors render `error.html`.
- Templates: `base.html` (black-and-white, Tailwind CDN, role-based nav), `home.html` (the 5 steps), `login.html`, `register.html`, `error.html`.
- Tests: `tests/conftest.py` (fresh in-memory DB per test, `as_role` fixture), `tests/core/test_auth.py` (7 tests).
- **Check it:** log in as `donor@demo.org` and open `/admin` → 403 page.

## Stage 2 — Ledger + needs (cases) + approval  [P0]
**Build**
- `services/ledger.py`: `append()` with the hash rule in the plan; `verify()` returns `{ok, checked, broken_at, reason}`.
- `services/cases.py`: create (PENDING), approve (sets cap → APPROVED), reject; separation of duties.
- Coordinator pages: "Post a need" form, "My needs" list. Admin page: pending queue with approve (cap) / reject.
- Public page `/ledger` with "Verify ledger" button.
- Privacy masking (T5): one `mask_name()` / `mask_phone()` helper used by every public template.
**Done when:** coordinator posts need → admin approves → ledger shows 2 entries and Verify is green; admin who created a case cannot approve it.

**As built (Stage 2, done Tue 8 Dec)**
- `app/core/ledger/service.py`: `append(event, col=, ref_id=, case_code=, facts=, extra=, actor=)` and `verify()`.
  - Hash rule as built: `SHA256(prev_hash | seq | event | canonical_json({col, ref_id, case_code, facts, extra}) | actor | at)`, genesis = 64 zeros.
  - `facts` = fields of the live record that must never change after the event (e.g. a case's `cap`, a donation's `amount`). `verify()` re-reads the live record and compares, so a direct MongoDB edit breaks at that entry. `extra` is hashed but not compared. Never put full beneficiary names/phones in facts or extra (the ledger is public).
  - `verify()` also checks every case's `raised`/`spent` equals the sum of its paid donations/purchases. Returns `{ok, checked, broken_at, reason, problems[], head}`.
- `app/core/cases/`: `models.py` (Pydantic `NeedIn`, 10-digit phone check), `service.py` (state machine: `create`, `approve` with cap ≤ estimate + 10%, `reject` with reason; separation of duties blocks approving/rejecting your own need and logs `case.self_approval_blocked`), `router.py`.
- Pages: `/coordinator` (post-a-need form with item rows, live estimate, "Use my location"; list of my needs), `/admin` (pending queue with Approve + cap / Reject + reason; all cases table), `/needs` (public approved needs with progress bars), `/case/{code}` (public case page, beneficiary masked, case ledger entries; pending/rejected cases hidden from the public), `/ledger` (public ledger table + "Verify ledger" button showing green INTACT or red TAMPERING DETECTED AT ENTRY #n), JSON: `/api/ledger`, `/api/ledger/verify`, `/api/cases`.
- Admins can also post needs (so separation of duties can be demoed with `admin@demo.org` + `admin2@demo.org`).
- `app/core/web.go(path, msg=, err=)`: redirect with a safely encoded message.
- Templates added: `_state.html` (state pill + progress macros), `coordinator.html`, `admin.html`, `needs.html`, `case.html`, `ledger.html`. Page slots available to add-ons: `home`, `nav_right`, `admin_top`, `admin_bottom`, `coordinator_side`, `case_main`, `case_side`.
- Tests: `tests/core/test_cases_ledger.py` (post/approve, self-approval blocked, cap limit, reject, validation, masking, tamper detection).
- **Check it:** log in as `coord@demo.org`, post a need; log in as `admin@demo.org`, approve it; open `/ledger` and press Verify → green. Tamper demo: in MongoDB Compass change the case's `cap`, press Verify → red at entry #2.

## Stage 3 — Razorpay test donations  [P0]
**Build**
- `services/payments.py`: `create_order(case, amount)` (rejects if amount > cap − raised), `verify_signature(order_id, payment_id, signature)`.
- `POST /donate/{case_id}/order` → returns order id + key id. Page opens Razorpay Checkout (`https://checkout.razorpay.com/v1/checkout.js`).
- `POST /donate/verify` → verifies signature → donation `paid`, case `raised += amount`, state → FUNDING, ledger entry, redirect to receipt.
- Receipt page `/receipt/{contribution_id}` with QR (qrcode lib, PNG inline) linking to `/trail/{contribution_id}`.
- If Razorpay keys are missing, the donate page shows "Razorpay test keys not configured" — never fakes a payment in the UI.
**Done when:** test card payment succeeds, donation appears, over-cap amount is refused, tampered signature is refused (unit test).

**As built (Stage 3, done Tue 8 Dec)**
- `app/core/donations/service.py`: `create_order(case_code, amount, donor)` (case must be APPROVED/FUNDING, min ₹10, amount ≤ cap − raised, creates Razorpay order in paise, saves donation `status=created` with a Contribution ID like `CN-7F3A9B21`); `verify_signature()` (HMAC-SHA256 of `order_id|payment_id` with the key secret, constant-time compare); `confirm_payment()` (bad signature → donation `failed` + ledger `donation.signature_rejected`; good → atomic cap re-check, `raised += amount`, APPROVED→FUNDING, ledger `donation.paid` with facts amount/contribution_id/case_id/payment_id, emits `donation.paid`). If the need filled up during payment the donation becomes `refund_due` and is not counted. `_razorpay_create_order()` is the only network call (tests replace it).
- `app/core/donations/router.py`: `POST /donate/{case_code}/order` (JSON for the Checkout script), `POST /donate/verify` (Checkout handler posts here), `POST /donate/failed`, `GET /receipt/{contribution_id}` (amount, need, Razorpay payment id, ledger entry # and hash; page slot `receipt` for the QR add-on), `GET /my-donations`.
- Case page: donate box (quick amounts, "All ₹x", Razorpay Checkout via `checkout.razorpay.com/v1/checkout.js`). Only donor accounts can donate (staff see a conflict-of-interest note). Without keys it shows "Razorpay test keys not configured" and no payment can start.
- Test cards (from Razorpay docs): Visa 4384 7968 2770 3274, Mastercard 5312 6865 5677 9641, any future expiry, any CVV, press Success on the mock bank page.
- Privacy fix from testing: public pages and `/api/cases` round GPS to 2 decimals (~1 km); staff see full precision.
- Tests: `tests/core/test_donations.py` (happy path, over-cap refused, tampered signature refused, staff/pending refused, edited donation amount caught by Verify, missing keys message). `tests/conftest.py` has `donate()` and `sign()` helpers and fakes Razorpay order creation.
- **Demo payment gateway (added Tue 8 Dec, team has no Razorpay keys — Razorpay needs a PAN):** `PAYMENT_MODE=auto` (default) uses Razorpay when both keys are set, otherwise a built-in demo gateway. `PAYMENT_MODE=demo` / `razorpay` forces one. Demo flow: `create_order` makes a local `order_demo_…` (same cap check, donation saved with `gateway: "demo"`) → browser goes to `GET /donate/demo/{order_id}` (black "DEMO PAYMENT GATEWAY · NO REAL MONEY" screen, Success / Failure buttons; only the donor who made the order can open it) → `POST /donate/demo/{order_id}/pay` signs `order_id|payment_id` with a server-side demo secret (`sha256("demo-gateway|" + JWT_SECRET)`) and auto-posts to the same `POST /donate/verify`, so signature check, cap race, ledger and receipt are identical to Razorpay. Ledger extra `gateway: "demo (no real money)"`; receipt says "DEMO PAYMENT". Failure marks the donation failed. Razorpay code is unchanged and used automatically once keys are added.
- **Check it:** with no keys in `.env`, log in as `donor@demo.org`, open an approved need, pay ₹500 → demo gateway screen → Success → receipt marked DEMO PAYMENT; try more than "still needed" → refused. With Razorpay keys: same, using test card 4384 7968 2770 3274.

## Stage 4 — Purchases and stock  [P0]
**Build**
- `services/inventory.py`: record purchase (vendor, invoice_no, amount, items, invoice file) → rejects if `spent + amount > raised`; creates batch per item (qty_in); stock out to case (qty_out ≤ balance).
- Case → ALLOCATED after first purchase.
- Admin pages: "Record purchase" for a case, "Stock" table with balances.
**Done when:** overspend refused, negative stock refused, case shows ALLOCATED, ledger entries added.

**As built (Stage 4, done Tue 8 Dec)**
- `app/core/files.py`: `save_upload(bytes, filename)` (JPG/PNG/WEBP/PDF, ≤ 8 MB, stored as `uploads/<sha256[:32]>.<ext>`, returns sha256), `path_of()` (blocks path traversal), `sha256_of()`.
- `app/core/inventory/service.py`: `record_purchase(case_code, vendor, invoice_no, amount, items, (bytes, filename), user, dispatch=True)`: case must be FUNDING/ALLOCATED; `spent + amount ≤ raised` (atomic); saves invoice; FUNDING→ALLOCATED; ledger `purchase.recorded` (facts amount, invoice_no, invoice_sha256, vendor, case_id); emits `purchase.recorded` and `proof.invoice_uploaded` (the purchase invoice is the invoice proof for Step 5). Creates one batch per item (`B-YYMMDD-XXXX`) with a `stock.moved` in-entry, and if `dispatch` is ticked moves it all out to the case. `stock_out(batch_id, qty, user)` refuses more than the balance (atomic).
- `verify()` now also checks each batch: `balance == qty_in − sum(out moves)`.
- Routes: `GET/POST /admin/purchase/{code}` (form: vendor, invoice no, amount, items prefilled from the need, invoice file, "dispatch now" tick), `GET /admin/stock` (stock register with "Out" per batch), `POST /admin/stock/{batch_id}/out`, `GET /uploads/{name}` (serves stored files).
- Admin desk has a new "Step 4 · Buy items" table (funded needs with unspent money). Nav: "Stock".
- Tests: `tests/core/test_inventory.py` (ALLOCATED after purchase, overspend refused, negative stock refused, cannot buy before funding, bad file type, path traversal, stock tamper caught).
- **Check it:** after a donation, log in as admin → Admin → "Record purchase" → upload any photo as invoice → case shows Allocated; try an amount above "unspent" → "Overspend blocked".

## Stage 5 — Proof, OTP, closure  [P0, plus S3 trail at the end]
**Build**
- `services/proofs.py`: save upload to `/uploads`, compute SHA-256; read GPS from EXIF (Pillow); fall back to browser geolocation fields.
- OTP: coordinator clicks "Send OTP to beneficiary" → 6-digit code stored hashed; code shown in a **Simulated SMS inbox** page `/sms-inbox` (clearly labelled). Beneficiary/coordinator enters it → `otp_verified_at`.
- When photo + invoice + OTP exist → PROOF SUBMITTED. Admin "Verify & close" → VERIFIED & CLOSED; "Send back" → ALLOCATED.
- `flags.py` with `raise_flag()`; closing is refused while the case has an open flag. Core emits every event in `01_PLAN.md` §5b.
- `/trail/{contribution_id}` follow-my-rupee page (C6): step-by-step timeline with ledger hashes, public names masked.
**Done when:** with `FEATURES=` empty, closure is impossible without all three proofs; the trail page shows every step; full flow PENDING → VERIFIED & CLOSED works.

**As built (Stage 5, done Tue 8 Dec)**
- `app/flags.py`: `raise_flag(case_id, rule, detail, actor)` (writes `flags` + ledger `flag.raised`; same rule+detail twice is ignored), `open_flags()`, `flags_for()`, `resolve_flag(flag_id, note ≥ 10 chars, admin)` (ledger `flag.resolved`). This is the only core write add-ons may use.
- `app/core/proofs/exif.py`: `read_exif(bytes)` → `{lat, lng, taken_at}` from EXIF GPS and DateTimeOriginal (Pillow).
- `app/core/proofs/service.py`: proofs are append-only docs in `proofs` (`kind` = photo/otp, `round`). `upload_photo()` (case must be ALLOCATED; GPS from EXIF, else browser lat/lng, else refused; ledger `proof.photo_uploaded`; the event carries photo + case GPS, dates and file name for the red-flag add-on). `send_otp()` (6 digits, stored only as HMAC hash, 10 min, max 5 tries; text goes to the `sms_inbox` collection = simulated SMS). `verify_otp()` (ledger `proof.otp_verified`). When invoice (a purchase) + photo + OTP exist for the current round → PROOF_SUBMITTED automatically. `close()` refuses: wrong state, missing proof, own case (separation of duties), any open flag. `send_back(reason)` → ALLOCATED with `proof_round + 1`, so a fresh photo and OTP are needed.
- Routes: `/deliver/{code}` (coordinator/admin: 3-proof checklist, photo upload with browser location fallback, "Send code to beneficiary", OTP entry), `/sms-inbox` (staff only, clearly labelled simulated, auto-refresh), `/admin/review/{code}` (invoices, photo with GPS vs need location, OTP time, red flags with Resolve note box, Verify & close / Send back), `/admin/flags/{id}/resolve`, `/trail/{contribution_id}` (public follow-my-rupee timeline: every step with ledger # and hash, this donor's payment highlighted, share %, live Verify badge, delivery photo; slot `trail`).
- Coordinator desk lists ALLOCATED needs under "Step 4 · Deliver"; Admin desk has "Step 5 · Verify proof and close" and a Flags column. Public case page shows "Where the money went" (invoices, photo, OTP with SHA-256 fingerprints).
- Tests: `tests/core/test_proofs.py` (EXIF read, full flow to CLOSED + trail, closure blocked without proofs, OTP wrong/limits, no-location refused, open flag blocks closure until resolved, send back needs new proof, admin can't close own case, SMS inbox staff only), `tests/core/test_events.py` (core emits contract events; a crashing listener is logged to `feature_errors` and the flow still completes).
- Privacy fixes after testing: every upload also gets a public copy `pub_<sha>.jpg` re-encoded **without EXIF** (no exact GPS); `/uploads/{name}` serves `pub_*` to anyone but originals only to staff. Public pages (case, trail) link the `pub_` copies; the original's SHA-256 stays on the ledger for auditors. "Send back" saves `sent_back_reason`, shown as a red banner on `/deliver/{code}` and on the coordinator desk.
- `create_app()` now clears event listeners, nav links and slots before building, so tests and reloads never double-register add-ons.
- **Check it (whole 5-step flow):** coord posts need → admin approves → donor pays → admin records purchase → coord opens "Collect proof", uploads a photo, presses "Send code", reads the code from SMS inbox, enters it → admin "Review proof" → Verify & close → donor opens "Follow my rupee" from My donations.


## Stage 5b — Proof without a phone + lighter admin work  [P0/P1, added Tue 8 Dec at the team's request]
**Why:** many beneficiaries have no phone or can't use an app; and the admin had too many separate pages.

**As built**
- **Proof ladder** (coordinator picks at the delivery step, method stored on the proof and the ledger):
  - A · code to the beneficiary's own or family phone (the phone on the need) — `method: "beneficiary"`, strongest.
  - B · code to a **village witness** — `method: "witness"`. Admin registers 1–2 trusted people per village at `/admin/witnesses` (`app/core/witnesses/`: name, phone, role = Panchayat member / ASHA worker / Teacher / SHG leader / Other, village; ledger `witness.added` / `witness.removed`). Only active witnesses of the beneficiary's village are offered; a witness can't be the beneficiary (same phone) or the person who posted the need (same name). The SMS goes to the witness.
  - C · **paper slip** — `POST /deliver/{code}/paper`: photo of a slip with thumb impression/signature next to the person and items. Proof `kind: "ack", method: "paper"`, ledger `proof.paper_ack_uploaded`, and core raises a **yellow `LOW_PROOF` flag** (`raise_flag(..., severity="yellow")`) that blocks closing until an admin resolves it with a call/visit note.
  - Event `proof.otp_verified` now fires for every confirmation with `data.method` = beneficiary / witness / paper.
- **Random spot check:** at every close the system picks about 1 in 10 cases (`SPOT_CHECK_RATE=0.1`, unpredictable, recorded in the `case.closed` ledger entry as `spot_check: true`). The case shows in the admin's Today list until the admin records "All good" or "Problem" with a note (ledger `spot_check.done`; "Problem" raises `SPOT_CHECK_PROBLEM`).
- **Today inbox** (`/admin`, `app/core/inbox.py`): one list of every admin task — approve need, undo auto-approval, buy items, check proof and close, open flag, spot check — each with its next-action buttons inline. Sorted red first, then amber/yellow, then green; oldest first within each.
- **Traffic-light checks** (`proofs.checks()`): invoice vs estimate (green ≤ estimate, amber ≤ +10%), photo distance to the need (green ≤ 1 km, amber ≤ 5 km, red beyond), confirmation method (green phone, amber witness, red paper), open flags, separation of duties. Shown in the inbox and on `/admin/review/{code}`. All-green proof cases get a one-click **Verify & close** inline.
- **Batch actions:** "✓ Close all clean (N)" (`POST /admin/close-all-clean`) closes only all-green cases, each as its own normal close on the ledger (`extra.batch: true`). "Approve ticked needs" (`POST /admin/approve-clean`) approves ticked needs at cap = estimate; needs the admin posted are skipped.
- **Purchase form** pre-filled from the need's items, and the amount pre-filled with min(estimate, unspent).
- **Risk-based auto-approve (P2, OFF by default):** set `AUTO_APPROVE_MAX=5000` to auto-approve needs under ₹5,000 when the coordinator has no open flags and the beneficiary phone matches no other need. Recorded as `case.approved` by `system:auto-approve` with `undo_until` (+24 h). Admin can "Undo auto-approval" (back to PENDING) while no donations have arrived (ledger `case.auto_approval_undone`). Off by default so the demo still shows a human approval.
- **Ledger change:** `verify()` now compares the **latest** recorded value of each fact with the live record (so a legitimate later change, like re-approval after an undo, is fine, but a silent DB edit is still caught).
- Tests: `tests/core/test_ladder_and_inbox.py` (witness flow, witness can't be beneficiary, paper slip → yellow flag blocks until resolved, close-all-clean + spot check, far photo not batch-closed, bulk approve skips own, auto-approve + undo, inbox order). Tests run with `SPOT_CHECK_RATE=0` and `AUTO_APPROVE_MAX=0` unless a test sets them.
- **Check it:** as admin add a witness for "Hosahalli" under Witnesses; as coordinator deliver a need from Hosahalli and choose "B · village witness"; the code appears in the SMS inbox addressed to the witness. Try "C · paper slip" on another need → admin sees a yellow LOW_PROOF flag. On Today, a clean case shows a green bar and "Close all clean".

## Stage 6 — P1 Wow: red flags, QR, dashboard, Impact alerts, daily anchor
Each item is its own folder under `app/features/` and its own name in `FEATURES`. Do not edit core files.
**Build**
- `redflags` (S2): listeners call `raise_flag()` for `INVOICE_OVER_ESTIMATE` (>10%), `PHOTO_FAR_FROM_SITE` (haversine >5 km), `INVOICE_REUSED`, `DUPLICATE_BENEFICIARY` (same phone, or same village + name similarity ≥ 0.9 via difflib), `SELF_APPROVAL` attempt, `PHOTO_REUSED` (`imagehash.phash` Hamming distance ≤ 5 to an earlier photo), `PHOTO_TOO_OLD` (EXIF date before case creation). Admin page lists flags; resolving needs a note (ledger entry via core).
- `qr` (S3): QR image on the receipt page slot, linking to `/trail/{contribution_id}`.
- `dashboard` (S5): public `/` totals, % verified, open flags, Leaflet + OpenStreetMap map of cases.
- `notify` (I1): on each case event, an in-app bell notification for every donor of that case, plus Gmail SMTP email if configured; each links to its ledger entry.
- Daily anchor (T1): `scripts/anchor.py` computes the ledger Merkle root and writes `anchors/YYYY-MM-DD.json`; `.github/workflows/anchor.yml` runs it daily and commits the file. Needs a read-only `MONGO_URL` repo secret.
**Done when:** `tests/core` passes with `FEATURES=` empty; with P1 on, a seeded fraud case shows its flag and cannot close, the QR opens the trail on a phone, a donor gets a bell + email per step, and editing an amount in Mongo makes Verify fail at that entry.

**As built (Stage 6, done Tue 8 Dec)** — all four add-ons are ON by default (`FEATURES=redflags,qr,dashboard,notify`); set `FEATURES=` to run core only.
- `app/features/redflags/` (`rules.py` pure checks, `listeners.py`, `router.py`, `templates/redflags_list.html`): on `purchase.recorded` → `INVOICE_OVER_ESTIMATE` (total invoices > estimate + 5%; the core cap already hard-blocks > 10%), `INVOICE_REUSED` (same invoice no. or same file on another need); on `proof.photo_uploaded` → `PHOTO_FAR_FROM_SITE` (> 5 km, haversine), `PHOTO_TOO_OLD` (EXIF date before the need was posted), `PHOTO_REUSED` (`imagehash.phash` distance ≤ 5 vs other needs' photos, or vs this need's photo from an earlier, sent-back round; own collection `redflags_photo_hashes`); on `case.created` → `DUPLICATE_BENEFICIARY` (same phone, or same village + name similarity ≥ 0.9); on `ledger.appended` of `case.self_approval_blocked` → `SELF_APPROVAL`. Writes only via `raise_flag()`. Page `/admin/flags` (nav "Red flags") and a red banner on Today via slot `admin_top`.
- `app/features/qr/`: QR code (qrcode lib, inline PNG) on the receipt via slot `receipt`, pointing at `<host>/trail/{contribution_id}`; also `GET /qr/{id}.png`. Uses the URL the page was opened with, so on a deployed site phones can scan it.
- `app/features/dashboard/`: public `/dashboard` (raised, spent, unspent, % of spending verified, needs closed, donors, open flags, live Verify badge, Leaflet + OpenStreetMap map of needs at ~1 km precision, popups HTML-escaped), `/api/stats`, and stat tiles on the home page via slot `home`.
- `app/features/notify/`: on `donation.paid`, `purchase.recorded`, `proof.otp_verified` (message says how delivery was confirmed), `case.closed`, `case.sent_back` → a notification for every donor of that need (`notifications` collection) with the ledger entry #. Bell with unread count in the top bar (slot `nav_right`), page `/notifications`. Email through Gmail SMTP only if `SMTP_USER` + `SMTP_APP_PASSWORD` are set, sent in a background thread.
- T1 daily anchor: `scripts/anchor.py` (Merkle root of all ledger hashes → `anchors/YYYY-MM-DD.json`; `--check` re-verifies every anchor file against the live ledger), `.github/workflows/anchor.yml` (00:00 IST daily + manual run; skips if the `MONGO_URL` repo secret is missing; commits the file).
- `create_app()` clears listeners/slots/nav before loading, so add-ons never register twice.
- Tests: `tests/features/test_p1.py` (12 tests; `tests/features/conftest.py` switches add-ons on per test with `@pytest.mark.features("...")`). Core tests still run with `FEATURES=` empty. Total 66 passed.
- **Check it:** deliver a need with a photo far from the village (or upload the same photo for two needs) → Today shows it red and it cannot close; open a receipt → QR; open `/dashboard`; log in as the donor → 🔔 shows each step.

## Stage 7 — P2 Delight, then P3 Polish
**Build (P2)**
- `myimpact` (I2): `/my-impact` with families helped, village map pins, verified amount, milestones, shareable QR card PNG.
- `concerns` (I4): public "Raise a Concern" form per case; admin answers publicly; question and answer recorded via the core ledger.
- `trust` (I4): NGO Trust Score out of 100 from verified %, median days to close, open flags, and unanswered concerns (that metric omitted if `concerns` is off).
- `signatures` (T2): Ed25519 key per staff user; signs approvals, purchases and closures into the optional `sig` field; Verify checks signatures only if this add-on is on.
**Build (P3)**
- `thanks` (I3): at OTP, beneficiary may leave a thank-you with a consent tick; delivered to that need's donors (through `notify` if on).
- `twofa` (T4): `pyotp` TOTP as the optional extra login step for admins; QR shown on first login.
**Done when:** core tests pass with these off; each add-on works when switched on.

**As built (Stage 7, done Tue 8 Dec)** — ON by default: `myimpact, concerns, trust, signatures, thanks`. `twofa` is OFF by default (keeps demo logins quick); add it to `FEATURES` to require it.
- `myimpact` (I2): `/my-impact` (donor): given, proven delivered, families helped, villages, milestones, Leaflet map (pins ~1 km); `/my-impact/card.png` 1080×1080 share card (Pillow) with a QR to `/dashboard`. Nav "My impact".
- `concerns` (I4): "Raise a concern" box on every public need (slot `case_side`, anyone, name optional); public list with answers (slot `case_main`); `/admin/concerns` to publish answers; banner on Today. Ledger events `concern.raised`, `concern.answered`.
- `trust` (I4): `/trust` and `/api/trust`, score card on the home page. 40 pts spending proven, 20 speed (median days approval→close; ≤ 14 full, 60+ zero), 20 open flags (−5 each), 20 concerns unanswered > 7 days (−5 each; part dropped and the rest rescaled if `concerns` is off).
- `signatures` (T2): Ed25519 key per staff member (`signing_keys`, private key encrypted with a key derived from `JWT_SECRET`). On `ledger.appended` for approvals, rejections, purchases, proofs, flag resolutions, send-backs and closes, the entry hash is signed and saved in the entry's `sig` field (outside the hash). `/signatures` lists public keys and checks every signature; the Verify ledger page shows a signatures line (slot `ledger_top`).
- `thanks` (I3): after a phone/witness confirmation, the deliver page (slot `deliver`) offers a thank-you box with a consent tick; shown on the need page and donors' trail pages; sent to donors' bells if `notify` is on. Not offered for paper-slip deliveries.
- `twofa` (T4): `post_login_hooks` sends admins to `/2fa/setup` (QR + secret for any authenticator app) or `/2fa`; only a correct TOTP code (pyotp, ±30 s) gives the full login cookie. Others log in as normal.
- Fixes from Stage 7 testing: `verify_all()` also reports staff entries (made after signing started) whose signature was removed, as "missing"; Trust Score leaves out parts with no data (no closed needs → no speed part) and shows "not enough data yet" when nothing is spent.
- Fixes from Stage 6 testing: `PHOTO_TOO_OLD` treats EXIF time as IST before comparing; dashboard tile "Needs approved"; "1 donor" singular.
- Tests: `tests/features/test_p2_p3.py` (my impact + card, concern raise/answer, trust score up after a close, trust without concerns, signatures valid/tampered, thank-you consent, 2FA setup/login, no 2FA when off). Total 75 passed.
- **Check it:** as the donor open "My impact" and download the card; on any need raise a concern, answer it as admin; open `/trust`; press Verify on `/ledger` → signatures line; after confirming a delivery save a thank-you; set `FEATURES=...,twofa` and log in as admin to see the 2FA QR.

## Stage 8 — Demo data, deploy, rehearse
**Build**
- `scripts/seed.py --demo`: 8 cases across states, 3 donors, 2 planted frauds (photo 18 km away; duplicate beneficiary), a demo photo with known GPS.
- Deploy to Render (free) with MongoDB Atlas M0; set env vars and `FEATURES`; test the QR on a phone.
- README with run steps. Record a 3-minute backup video.
**Done when:** deployed URL runs the full demo script in `01_PLAN.md` §7 in under 5 minutes.

**As built (Stage 8, done Tue 8 Dec)**
- `app/demo.py` `seed_demo()`: runs at startup when `DEMO_DATA=true` and there are no needs. Creates 2 more donors (`arjun@demo.org`, `meera@demo.org`), 3 village witnesses, and 9 needs through the real services (so the ledger, events, red flags, alerts and signatures all happen for real): TL-0001 closed; TL-0002 closed via witness; TL-0003 proof submitted, all green; TL-0004 proof submitted with a photo 18 km away (PHOTO_FAR_FROM_SITE); TL-0005 bought, waiting for delivery; TL-0006 funding ₹2,000 of ₹6,000 with one public concern; TL-0007 approved, no donations; TL-0008 pending, DUPLICATE_BENEFICIARY of TL-0001; TL-0009 pending, clean. Payments use the demo gateway (`create_order(..., force_gateway="demo")`). Also `python -m scripts.seed --demo`.
- `app/core/demo_tools.py`: admin "Tamper demo" page (`/admin/demo-tools`, only if `DEMO_TOOLS=true`): edits the DB directly (inflate a donation ×10, or rewrite an old ledger entry), jumps to Verify (red at the exact entry), "Undo" restores. Works with the in-memory DB, so no Compass needed.
- Offline look: Tailwind is pre-built to `app/static/tailwind.css` (`tailwind.config.js`; rebuild with `npx tailwindcss@3 -c tailwind.config.js -i in.css -o app/static/tailwind.css --minify` where in.css has the 3 `@tailwind` lines) and Leaflet is vendored in `app/static/vendor/leaflet/`. Only OpenStreetMap map tiles still need internet.
- Deploy: `render.yaml` (Render Blueprint, free plan, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/health`, `JWT_SECRET` generated). README rewritten with a 2-minute run guide. Demo script in `docs/05_DEMO_SCRIPT.md`.
- Tests: `tests/core/test_demo.py` (seed states, planted flags, Verify green, tamper → red → undo → green, tools hidden when off). Tests run with `DEMO_DATA=false`.
- Not done here (needs the team): actually deploying to Render with their account, recording the backup video, rehearsing.

## Stage 10 — Team ideas (approved and built Wed 9 Dec)  [P4]
Seven add-ons, each in its own folder, on by default, switchable in `FEATURES`. Per the team's rule (9 Dec), **no tests were run while building**; test files were written (`tests/features/test_voice.py`, `test_catalog.py`, `test_fairprice.py`, `test_livewall.py`, `test_tracker.py`, `test_whatsapp.py`, `test_tax80g.py`) and every manual check is in the project's `testing/HOW_TO_TEST.md` (section "Stage 10"). Run them all once the build is complete.

Small core changes, made so add-ons can plug in (no add-on imported by core):
- `coordinator.html`: slot `need_form` at the top of the need form, an empty `<datalist id="item-list">`, "+ add item row", and an anchor `#need-form-after-items`.
- `web.py`: `register_inbox(fn)` / `inbox_extra(user)`; `inbox.build()` adds these tasks (kind `addon`, with `title`, `level`, `since`, `body`, `actions`); `admin.html` draws them.
- `trail.html`: slot `trail_top` above the steps.
- `config.py`: `NGO_*`, `TAX_SECTION_CODE`, `WALL_AMOUNT`, `WALL_CASE` (see `.env.example` and doc 04).

**As built**
- `voice` (F1): mic box in slot `need_form`; language select en-IN / kn-IN / hi-IN; browser `webkitSpeechRecognition` (Chrome/Edge, needs internet), plus a text box for typing or pasting. `POST /voice/parse` (`app/features/voice/parse.py`) uses plain rules: keywords for name / village / phone in English, Hindi and Kannada; number words become digits; an item word list plus approved `catalog_items` (read only). It returns `ben_name`, `ben_phone`, `ben_village`, `title`, `items[{name, qty, unit_cost}]`, `missing`. JS fills only empty fields and adds item rows. Nothing is saved until the coordinator presses Post.
- `catalog` (F2): collection `catalog_items` {name, unit, ref_price, aliases, status pending/approved/rejected, proposed_by…}, seeded with 16 starter items. `/catalog` (coordinator + admin, nav "Items") lists items and has a propose form; a duplicate name is refused. A pending item becomes a Today task (amber) via `register_inbox`; `POST /catalog/{id}/decide` is admin only and never by the proposer. Ledger events `catalog.proposed`, `catalog.approved`. The slot fills the item datalist and puts the reference price in an empty "₹ each" box.
- `fairprice` (F3): `data/prices.json` holds a sample all-India retail snapshot (20 food items, labelled sample) with `tolerance_pct` 20. `prices.check(items)` matches names (en/hi/kn words), understands sizes in names ("Rice 25 kg", "Oil 500 ml") and returns per-item fair price and over %. `POST /fairprice/estimate` drives a live box under the items. Listeners: `case.created` raises yellow `ABOVE_FAIR_PRICE` when food items are ≥ 20% above fair; `purchase.recorded` raises yellow `BILL_ABOVE_MARKET` when every bill item has a market price and the bill is ≥ 20% above. `scripts/refresh_prices.py my.csv "2026-12-09 DoCA"` loads real prices.
- `livewall` (F4): `/wall` is a standalone full-screen page (QR to `/wall/give`, now-funding bar, Leaflet map, latest gifts with ledger # and hash, 24 h totals), polling `/wall/feed` every 2 s. `/wall/give` (phone) asks for a first name and "show my name", creates a normal donor account (`guest-…@wall.trustledger`) through core `create_user`, logs it in, calls core `create_order` for `WALL_AMOUNT` on `WALL_CASE` or the open need with most left, then goes to the demo gateway. Display names are first names (if allowed), "A kind guest" otherwise, masked names for regular donors; pins rounded to 2 decimals. Nav "Live Wall" (admin). The QR uses `BASE_URL` unless it is localhost, then the address the page was opened on.
- `tracker` (F5): `/track/{cid}` plus a map at the top of the trail page (slot `trail_top`) and a button on the receipt. Four stops: You → NGO (`NGO_LAT/LNG`) → Vendor (no saved location, drawn 60% of the way and labelled approximate) → Village (rounded). Each done stop shows its proof (payment id, invoice link, delivery method + photo link) and ledger # / hash; stops not reached are grey. A ₹ coin animates along the done legs (Replay button). `/api/track/{cid}` returns JSON.
- `whatsapp` (F6): `https://wa.me/?text=` buttons. Need page: "Ask friends" (amount still needed) or, once closed, "Share the delivery proof". Receipt: "Share that I gave". Trail: "Share this trail". Only public, masked info and links.
- `tax80g` (F7): `/tax/profile` (donor saves PAN, checked as ABCDE1234F, and address once; collection `tax_profiles`). `/tax/receipt/{cid}` (owner donor or admin) shows NGO name, address, PAN, 80G URN and validity, receipt no `80G/<FY>/<cid>`, donor details, amount in words (Indian system), mode and type. It is stamped "SAMPLE ONLY · NOT VALID FOR TAX" for demo-gateway payments or sample NGO numbers. `/admin/tax` (nav "Tax (80G)") previews the year with warnings (missing PAN, demo payments, sample 80G number). `/admin/tax/10bd.csv?fy=2026-27` gives one row per donor in the 12 Form 10BD columns and writes ledger event `tax.statement_exported`. FY runs April–March in IST. Law check (9 Dec 2026): from 1 Apr 2026 the Income-tax Act, 2025 applies; 80G is section 354, and 10BD / 10BE are now Form No. 113 / 114. Have the accountant confirm the current layout before filing.
- Tailwind CSS rebuilt for the new pages.
- **Check it:** see `testing/HOW_TO_TEST.md` → Stage 10.

## Stage 11 — New look + road-following tracker (Wed 9 Dec)  [P4]
- **Look:** see `06_DESIGN_PLAN.md` §11 (as built). Templates and CSS only; routes, services and tests are unchanged. Rebuild Tailwind after template edits.
- **Tracker roads:** `app/features/tracker/routes.py`. Each leg (NGO → vendor, vendor → village) comes from the free OSRM service (`OSRM_URL`, default router.project-osrm.org, no key, max 1 request/s). It is looked up in this order: the bundled file `data/routes.json` (written by `python -m scripts.fetch_routes`), then the `route_cache` collection, then a live fetch (4 s timeout, a failure is retried after 10 min). Routes are warmed in the background at startup and on `case.approved`, `purchase.recorded` and `proof.otp_verified`. The donor → NGO leg is an online payment, so it is drawn as a curved dotted arc, not a road. If there is no route, a straight dashed line is drawn. `ROUTING=off` disables network calls (tests set this). The browser animates the ₹ coin by distance along the road points.
- Tests written, not run: `tests/features/test_tracker.py` (legs fall back to straight lines with routing off; a cached route is used).

## Optional stages (only if Stage 8 passes before Wed midnight)
9a Offline PWA for coordinators · 9b close-the-gap nudge · 9c delivery promise date · 9d live counter · 9e SSE live updates · 9f open data API + standalone `verify.py` · 9g Razorpay webhooks · 9h donor-consent reallocation + test refunds · 9i vendor price benchmark · 9j overhead meter · 9k idle-fund alarm · 9l PDF receipts · 9m Kannada/Hindi · 9n coordinator score.

## Stage 12 — Deploy prep: Render free + Atlas free (Wed 9 Dec)

**Why:** the demo uses 3 laptops with 3 logins, so the app runs online. Render's free disk is wiped on every restart or redeploy, so files must live in the database.

**As built**
- `app/core/files.py`: `write_file()` / `read_file()` store uploads in the MongoDB collection `file_blobs` (`_id` = file name, `data` = bytes) when `FILE_STORE=db`, or `auto` with a real database. Otherwise they go in the `uploads/` folder. Reads fall back to the folder. `sha256_of()` reads through `read_file()`.
- `/uploads/{name}` returns the bytes from `read_file()`. Access rules are unchanged: `pub_*` files are public, originals are staff only.
- Red-flag photo reuse hashes the bytes from `read_file()`.
- `app/config.py`: `MONGO_URI` is accepted as another name for `MONGO_URL`. `file_store` setting added.
- `render.yaml`: branch `claude/project-thread-m75ra5`, `autoDeploy: true`, `MONGO_URL` and `BASE_URL` as dashboard secrets, `FILE_STORE=db`, `PAYMENT_MODE=demo`, `ROUTING=osrm`.
- Seeding was already safe: demo users are upserted, demo needs load only when there are none, and catalog items only when the catalog is empty.
- Guide: `07_DEPLOY_GUIDE.md`.

**Done when:** `/health` answers on the onrender.com address; a photo uploaded before a restart still shows after it; 3 laptops are logged in at once; the Live Wall QR shows the onrender.com address.

## Stage 13 — General Fund: "Give where it's needed most" (Wed 9 Dec)

**Why:** the team asked for donors to be able to give without picking a need, with the admin deciding where it goes.

**As built (core, because it is part of the money flow)**
- `app/core/donations/service.py`:
  - `create_general_order()` makes a donation with `kind="general"`, no need, and `allocated=0`.
  - `confirm_payment()` uses the same signature check, then writes the ledger entry `fund.donation_paid`.
  - Helpers `given_query()` and `at_needs_query()` stop shares from being counted twice.
- `app/core/fund/service.py`: `allocate(code, amount, admin)`:
  - checks that the need is open, the amount fits under its cap and the pool has enough, and that the admin did not post the need;
  - adds to the need's raised total atomically;
  - draws gifts oldest first;
  - each piece becomes a paid donation on the need with `kind="share"` and `from_contribution`, plus two ledger entries: `donation.paid` on the need (`extra.from_fund`) and `fund.allocated` (the gift's new `allocated` total, as a checked fact);
  - emits `donation.paid` (with `from_fund`) so donor alerts work.
  - Also in this file: `suggestions()` (tags "Closest to fully funded", "Waiting longest", "No donations yet"), `idle()`, `totals()`, and `check()`, which `ledger.verify()` calls to confirm each gift's shares add up to `allocated`.
- Pages:
  - `/give` (donor, `give.html`)
  - `/admin/fund` plus POST `/admin/fund/allocate` (`fund_admin.html`)
  - receipt: a fund gift lists its shares, and a share links back to its gift
  - `/trail/` and `/track/` for a fund gift redirect to its receipt
  - My donations shows "General Fund"
  - links on the home and needs pages, and nav for donor and admin
- Today inbox: a "Share the General Fund" task. It is amber when money is waiting, and red when a gift has waited more than `FUND_IDLE_DAYS`.
- Add-ons, read-only changes:
  - dashboard: pool tiles
  - Live Wall: fund gifts show as "General Fund", shares are not shown twice
  - My Impact: "given" counts gifts, not shares
  - 80G: a share's receipt points to the gift, the 10BD export skips shares and lists fund gifts as "Others"
  - notify: "The NGO locked ₹… of your General Fund gift…"
  - tracker and WhatsApp: guards for fund gifts
- Demo data: one ₹3,000 General Fund gift from Arjun, waiting to be shared. It is only loaded on a fresh database.
- Tests: `tests/core/test_fund.py`, written but not run.

**Done when:** a donor gives to the fund, and the admin shares part of it to a need. The need's raised total goes up, the donor's receipt lists the share, the share's trail opens, Verify is green, and editing `allocated` in the database turns Verify red.

## Stage 15 — Money saved (Wed 9 Dec)

**Why:** the team asked for the app to show money saved when buying comes in under plan.

**As built** (add-on `app/features/savings/`, read-only, `FEATURES` includes `savings`)
- For each need with a recorded bill, the add-on works out two figures:
  - **saved vs plan:** the approved estimate minus the bills
  - **saved vs market:** the fair-price list total minus the bills. This is shown only when every billed item is on the fair-price list.
- The figures appear on the need page (side panel), the donor's trail and receipt, and as a "Saved by smart buying" total on home.
- The panel also shows any donated money not spent yet. It stays locked to the need and on the ledger.
- Demo data: TL-0001 was bought ₹300 under plan and TL-0002 (wheelchair) ₹450 under plan.
- Tests: `tests/features/test_savings.py`, written but not run.
- **Leftover money (team decision, 9 Dec: move it to the General Fund).** `proofs.close()` calls `fund.move_leftover()`.
  - It works out raised minus spent. If that is above 0, it lowers the need's raised total and creates a General Fund gift (`source="leftover"`, `from_case`).
  - It records the move in `leftover_moves` and writes the ledger entry `fund.leftover_moved`.
  - It emits `fund.leftover_moved`, and the notify add-on tells the need's donors.
  - `verify()` takes the moves into account (raised = paid donations on the need minus moves out).
  - Leftover gifts are not counted as new donations: they are left out of the Live Wall, 80G and the donor counts.
  - The savings panel says "The leftover ₹X moved to the General Fund".

## Demo data trimmed + plain-language ledger (Wed 9 Dec, night)

**Why:** the team asked to keep only the needs the demo uses, and to make the ledger understandable to a normal person.

- `app/demo.py` now seeds **6 needs** instead of 9. The old TL-0002 (witness close), TL-0007 (blankets) and TL-0009 (clean pending) are gone, so the codes were renumbered:
  - TL-0001: closed and clean. It has the full trail, map, thank-you note and ₹300 saved; its leftover went to the General Fund.
  - TL-0002: wheelchair, proof submitted, all green (close it live). Bought ₹450 under plan.
  - TL-0003: sewing machine, delivery photo about 18 km away (planted fraud; closing is blocked).
  - TL-0004: medicines, bought and waiting for delivery. It is placed at the venue and delivered live.
  - TL-0005: solar lamps, ₹2,000 of ₹6,000 raised. It is the target for the Live Wall and the General Fund, and has a public question.
  - TL-0006: pending, same beneficiary phone as TL-0001 (planted duplicate).
  - Also seeded: a ₹3,000 General Fund gift from Arjun and 3 village witnesses. The demo script and test guide use the new codes.
- **Ledger page (`/ledger`) rewritten for normal users:**
  - It is titled "The public record book", with a 3-card explainer (sealed notebook, check it yourself, private details hidden).
  - Each entry is a card with an icon, a plain title and one sentence. `app/core/ledger/plain.py` turns each event into words.
  - Staff are shown by role ("An admin"), never by email.
  - Filter chips: Money, Proof, Steps, Warnings, Questions.
  - Hashes are tucked under "Technical details".
  - The Verify result reads "✓ Nothing has been changed" or "✗ Something was changed at record #N".

## Stage 17 — Website review fixes, realistic demo data, Trust Score rework (Wed 9 Dec, late night)

**Why:** the honest website review listed small polish problems and "fake-looking" demo data. The team asked to fix all of them and to keep the Trust Score, framed so donors know which NGO to give to and NGOs are pushed to work harder.

- **Money and words:**
  - every rupee amount now has Indian-style commas (₹12,500)
  - "(s)" plurals were replaced by real words (`plural` filter in `app/core/web.py`)
  - red-flag codes are shown in plain words (`flag_label` filter, for example "Photo taken far from the home"), with the code kept small beside it
  - the admin greeting follows the IST time of day
- **Privacy:**
  - the signatures page no longer shows staff emails
  - GPS in the ledger's "Technical details" is rounded to 2 decimals
- **Small fixes:**
  - Live Wall label: "Given · 24 h (incl. General Fund)"
  - friendly messages when the phone's location is refused
  - hashes don't wrap
  - no count-up animation on payment and receipt pages
  - screen-reader labels on the post-need and purchase forms
  - a legend under the dashboard map, with plain state names in the popups
- **Realistic demo data (`app/demo.py`):**
  - delivery photos are drawn scenes (home, person, boxes) with GPS
  - bills look like shop bills (shop name, bill number, items, total), marked "demo illustration"
  - the seed runs on a timeline of the last 3 weeks, using `_at(days_ago, hour)`, which moves the app clock while seeding. For example, TL-0001 was posted 20 days ago and closed 11 days ago, and TL-0006 was posted yesterday. The ledger still verifies green.
  - purchases are recorded by the main admin (`admin@demo.org`)
- **Trust Score (`app/features/trust`):**
  - the page explains why it exists (for donors: which NGO to trust; for NGOs: what to improve)
  - each part shows "How the NGO raises it"
  - the proof part is now "Spending proven on time". Money on bought needs that are still waiting for proof after `DELIVERY_DAYS = 14` counts against the NGO.
  - the demo NGO scores about 90/100

## Stage 18 — Gemini second opinion on prices (Thu 10 Dec)

**Why:** the team wanted live prices. The rule-based fair-price snapshot stays the official check, and Gemini adds an optional, clearly labelled second opinion.

- **Add-on:** `app/features/aiprice/` (in `FEATURES` by default).
  - It uses the `need_form` slot to put a button right under the fair-price box.
  - `POST /aiprice/ask` (coordinator or admin only) calls `generateContent` on `GEMINI_MODEL` (default `gemini-2.5-flash-lite`, whose free tier includes Google Search grounding), with the `google_search` tool.
  - If the model refuses the tool, it asks again without Search, and the answer is labelled "from the model's own knowledge".
- **Answer:** a low / high / typical price per item and unit, a verdict on the price typed (fair / looks high / below range), up to 4 source links, the model name and the time.
- **Safety:**
  - The answer is advice only. It never raises flags and never writes to the database.
  - Errors (bad key, free limit reached, timeout, unreadable answer) show a polite line, and the form still works.
  - Identical questions are cached for 1 hour.
  - The button is hidden without `GEMINI_API_KEY`. `/aiprice/status` shows whether it is on.
- **Also:** `/health` now returns the live `commit` and `branch` (from Render's `RENDER_GIT_COMMIT` / `RENDER_GIT_BRANCH`).
