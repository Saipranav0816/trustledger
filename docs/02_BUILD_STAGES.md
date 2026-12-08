# 02 — BUILD STAGES: how each stage is built

> Handoff document 2 of 3. Read `01_PLAN.md` first for context.
> Build stages strictly in order. Each stage ends with a **Done when** check. Do not start a stage until the previous one passes.
> After every stage, update `03_STATUS.md`.

## Folder layout (target)

Core and features are separated so nothing cascades (rules in `01_PLAN.md` §5b).

```
trustledger/
├── docs/                         01_PLAN.md, 02_BUILD_STAGES.md, 03_STATUS.md
├── app/
│   ├── main.py                   creates app, mounts core routers, then loads enabled features
│   ├── config.py                 .env settings incl. FEATURE_* flags
│   ├── db.py                     pymongo client (mongomock for tests)
│   ├── events.py                 emit() / on(); listeners wrapped in try/except
│   ├── guards.py                 check(step, obj) -> list of blockers; crash-safe
│   ├── core/                     P0 only. Never imports app.features
│   │   ├── auth/  cases/  donations/  inventory/  proofs/  ledger/  privacy/
│   │   │          (each: router.py, service.py, models.py)
│   │   └── templates/            base.html with feature slots
│   └── features/                 one folder per add-on; may import core, never each other
│       ├── __init__.py           loads features whose FEATURE_<NAME>=1
│       ├── trail/  redflags/  dashboard/  concerns/  photofraud/  signatures/
│       └── notify/  myimpact/  thanks/  twofa/
│                                 (each: __init__.py register(), router.py, service.py, listeners.py, templates/)
├── uploads/                      gitignored
├── scripts/                      seed.py, anchor.py
├── .github/workflows/anchor.yml  nightly anchor (T1)
├── tests/core/  tests/features/<name>/
├── requirements.txt  .env.example  README.md
```

**Stage rule:** stages 1 to 5 touch only `app/core`, `events.py`, `guards.py`. Stages 6 and later add folders under `app/features/` and must not edit core files, except to emit a new event already listed in `01_PLAN.md` §5b.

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
- `events.py` and `guards.py` (empty registries) so later features can plug in. Core calls `guards.check("login", user)` after password check.
**Done when:** `uvicorn app.main:app` runs, login works for all 3 users, a donor gets 403 on `/admin`.

## Stage 2 — Ledger + needs (cases) + approval  [P0]
**Build**
- `services/ledger.py`: `append()` with the hash rule in the plan; `verify()` returns `{ok, checked, broken_at, reason}`.
- `services/cases.py`: create (PENDING), approve (sets cap → APPROVED), reject; separation of duties.
- Coordinator pages: "Post a need" form, "My needs" list. Admin page: pending queue with approve (cap) / reject.
- Public page `/ledger` with "Verify ledger" button.
- Privacy masking (T5): one `mask_name()` / `mask_phone()` helper used by every public template.
**Done when:** coordinator posts need → admin approves → ledger shows 2 entries and Verify is green; admin who created a case cannot approve it.

## Stage 3 — Razorpay test donations  [P0]
**Build**
- `services/payments.py`: `create_order(case, amount)` (rejects if amount > cap − raised), `verify_signature(order_id, payment_id, signature)`.
- `POST /donate/{case_id}/order` → returns order id + key id. Page opens Razorpay Checkout (`https://checkout.razorpay.com/v1/checkout.js`).
- `POST /donate/verify` → verifies signature → donation `paid`, case `raised += amount`, state → FUNDING, ledger entry, redirect to receipt.
- Receipt page `/receipt/{contribution_id}` with QR (qrcode lib, PNG inline) linking to `/trail/{contribution_id}`.
- If Razorpay keys are missing, the donate page shows "Razorpay test keys not configured" — never fakes a payment in the UI.
**Done when:** test card payment succeeds, donation appears, over-cap amount is refused, tampered signature is refused (unit test).

## Stage 4 — Purchases and stock  [P0]
**Build**
- `services/inventory.py`: record purchase (vendor, invoice_no, amount, items, invoice file) → rejects if `spent + amount > raised`; creates batch per item (qty_in); stock out to case (qty_out ≤ balance).
- Case → ALLOCATED after first purchase.
- Admin pages: "Record purchase" for a case, "Stock" table with balances.
**Done when:** overspend refused, negative stock refused, case shows ALLOCATED, ledger entries added.

## Stage 5 — Proof, OTP, closure  [P0, plus S3 trail at the end]
**Build**
- `services/proofs.py`: save upload to `/uploads`, compute SHA-256; read GPS from EXIF (Pillow); fall back to browser geolocation fields.
- OTP: coordinator clicks "Send OTP to beneficiary" → 6-digit code stored hashed; code shown in a **Simulated SMS inbox** page `/sms-inbox` (clearly labelled). Beneficiary/coordinator enters it → `otp_verified_at`.
- When photo + invoice + OTP exist → PROOF SUBMITTED. Admin "Verify & close" → VERIFIED & CLOSED; "Send back" → ALLOCATED.
- Core calls `guards.check("case.close", case)` before closing and emits every event in `01_PLAN.md` §5b.
- Then build S3 as the first feature folder `features/trail` (receipt QR → `/trail/{contribution_id}`), proving the plug-in pattern works.
**Done when:** closure is impossible without all three proofs; full flow PENDING → VERIFIED & CLOSED works.

## Stage 6 — P1 Wow features: red flags, dashboard, concerns + Trust Score, photo fraud, signatures
**Build**
- `services/flags.py` rules, run on each relevant event: `INVOICE_OVER_ESTIMATE` (>10%), `PHOTO_FAR_FROM_SITE` (haversine >5 km), `INVOICE_REUSED`, `DUPLICATE_BENEFICIARY` (same phone, or same village + name similarity ≥ 90 via difflib), `SELF_APPROVAL` attempt.
- Close is blocked while any flag is open; admin resolves with a note (ledger entry).
- `/` public dashboard: totals, % verified, open flags, Leaflet map of cases.
- `/ledger` verify page shows red row at the broken entry.
- Photo fraud (T3): store `imagehash.phash` of each photo; Hamming distance ≤ 5 to any earlier photo → `PHOTO_REUSED` flag; EXIF date before case creation → `PHOTO_TOO_OLD` flag.
- `features/concerns` (I4): public concern form + admin public answer + Trust Score.
- `features/signatures` (T2): Ed25519 key per staff user; listener on `ledger.appended` signs approvals, purchases and closures into its own `signatures` collection; ledger page shows a tick.
- Each item above is its own folder + flag; the redflags guard on `case.close` is the only blocker.
**Done when:** with all P1 flags off, `tests/core` still passes; with them on, a seeded fraud case shows its flag and cannot close; editing a donation amount directly in Mongo makes Verify fail at that entry.

## Stage 7 — P2 Delight: Impact Loop, admin 2FA
**Build**
- `services/notify.py`: on every case step, create a notification for each donor of that case (in-app bell with unread count) and send email via Gmail SMTP if configured. Each message links to the ledger entry (I1).
- `/my-impact`: families helped, map pins of villages, verified amount, milestones (first donation, first closed case, ₹10k verified...), shareable QR card PNG (I2).
- Thank-you messages from Stage 5 delivered to donors as notifications (I3).
- `/concern/{case_code}`: public form; admin answers publicly; question and answer are ledger entries. Trust Score service: 100 × weighted mix of verified %, median days to close, open flags, unanswered concerns, shown on the dashboard (I4).
- `features/twofa` (T4): `pyotp` TOTP for admins via the `login` guard; QR shown on first login.
- I1, I2, I3 each in their own folder (`notify`, `myimpact`, `thanks`; thanks listens to `proof.otp_verified`).
**Done when:** core tests pass with P2 flags off; a donor sees a bell notification and email at each step, My Impact shows correct numbers, a concern and its answer appear on the public case page and in the ledger.

## Stage 8 — Demo data, nightly anchor (P2), deploy, rehearse
**Build**
- Nightly anchor (T1): `scripts/anchor.py` computes the ledger Merkle root and writes `anchors/YYYY-MM-DD.json`; `.github/workflows/anchor.yml` runs it nightly (cron) and commits the file. Needs a read-only `MONGO_URL` repo secret.
- `scripts/seed.py --demo`: 8 cases across states, 3 donors, 2 planted frauds (photo 18 km away; duplicate beneficiary), a demo photo with known GPS.
- Deploy to Render (free) with MongoDB Atlas M0; set env vars; test QR on a phone.
- README with run steps. Record a 3-minute backup video.
**Done when:** deployed URL runs the full demo script in `01_PLAN.md` §7 in under 5 minutes.

## Optional stages (only if Stage 8 passes before Wed midnight)
9a Offline PWA for coordinators · 9b close-the-gap nudge · 9c delivery promise date · 9d live counter · 9e SSE live updates · 9f open data API + standalone `verify.py` · 9g Razorpay webhooks · 9h donor-consent reallocation + test refunds · 9i vendor price benchmark · 9j overhead meter · 9k idle-fund alarm · 9l PDF receipts · 9m Kannada/Hindi · 9n coordinator score.
