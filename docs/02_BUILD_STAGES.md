# 02 — BUILD STAGES: how each stage is built

> Handoff document 2 of 3. Read `01_PLAN.md` first for context.
> Build stages strictly in order. Each stage ends with a **Done when** check. Do not start a stage until the previous one passes.
> After every stage, update `03_STATUS.md`.

## Folder layout (target)

```
trustledger/
├── docs/                      01_PLAN.md, 02_BUILD_STAGES.md, 03_STATUS.md
├── app/
│   ├── main.py                FastAPI app, mounts routers, static, templates
│   ├── config.py              reads .env (pydantic-settings)
│   ├── db.py                  pymongo client + indexes
│   ├── security.py            bcrypt, JWT cookie, current_user, require_role()
│   ├── models.py              Pydantic request models
│   ├── services/
│   │   ├── ledger.py          append(), verify()
│   │   ├── cases.py           state machine + transitions
│   │   ├── payments.py        Razorpay order + signature verify
│   │   ├── inventory.py       batches, stock in/out
│   │   ├── proofs.py          uploads, EXIF GPS, OTP
│   │   └── flags.py           red-flag rules
│   ├── routers/               auth.py, cases.py, donations.py, inventory.py, proofs.py, admin.py, public.py
│   ├── templates/             Jinja2 pages (base.html + one per page)
│   └── static/                app.js, small CSS
├── uploads/                   uploaded files (gitignored)
├── scripts/seed.py            demo users + demo cases (incl. planted frauds)
├── tests/                     pytest (uses mongomock)
├── requirements.txt
├── .env.example
└── README.md                  how to run
```

## Conventions
- Every state change goes through `services/`; routers never write to Mongo directly except reads.
- Every write that matters calls `ledger.append(event, ref_id, payload, actor)`.
- Money is stored as integer **rupees** in the app, converted to paise only for Razorpay.
- Times in UTC ISO strings; shown in IST in templates.
- Pages: black text on white, `font-mono` for IDs and hashes, one accent: red for flags/broken chain, green for verified.
- Demo logins (seeded): `admin@demo.org`, `coord@demo.org`, `donor@demo.org`, password `demo1234`.

---

## Stage 1 — Skeleton, database, login, roles
**Build**
- `requirements.txt`: fastapi, uvicorn[standard], pymongo, pydantic-settings, python-jose[cryptography], bcrypt, python-multipart, jinja2, razorpay, qrcode[pil], pillow, mongomock, pytest, httpx.
- `config.py`, `db.py` (if `MONGO_URL` is `mongomock://` use mongomock for tests/offline).
- `security.py`: hash/verify password, JWT in HttpOnly cookie `tl_token`, `current_user`, `require_role(*roles)`.
- Routes: `GET/POST /login`, `GET /logout`, `GET/POST /register` (donor self-register only; coordinators/admins are seeded).
- `base.html` with nav that changes per role.
- `scripts/seed.py` creates the 3 demo users.
**Done when:** `uvicorn app.main:app` runs, login works for all 3 users, a donor gets 403 on `/admin`.

## Stage 2 — Ledger + needs (cases) + approval
**Build**
- `services/ledger.py`: `append()` with the hash rule in the plan; `verify()` returns `{ok, checked, broken_at, reason}`.
- `services/cases.py`: create (PENDING), approve (sets cap → APPROVED), reject; separation of duties.
- Coordinator pages: "Post a need" form, "My needs" list. Admin page: pending queue with approve (cap) / reject.
- Public page `/ledger` with "Verify ledger" button.
**Done when:** coordinator posts need → admin approves → ledger shows 2 entries and Verify is green; admin who created a case cannot approve it.

## Stage 3 — Razorpay test donations
**Build**
- `services/payments.py`: `create_order(case, amount)` (rejects if amount > cap − raised), `verify_signature(order_id, payment_id, signature)`.
- `POST /donate/{case_id}/order` → returns order id + key id. Page opens Razorpay Checkout (`https://checkout.razorpay.com/v1/checkout.js`).
- `POST /donate/verify` → verifies signature → donation `paid`, case `raised += amount`, state → FUNDING, ledger entry, redirect to receipt.
- Receipt page `/receipt/{contribution_id}` with QR (qrcode lib, PNG inline) linking to `/trail/{contribution_id}`.
- If Razorpay keys are missing, the donate page shows "Razorpay test keys not configured" — never fakes a payment in the UI.
**Done when:** test card payment succeeds, donation appears, over-cap amount is refused, tampered signature is refused (unit test).

## Stage 4 — Purchases and stock
**Build**
- `services/inventory.py`: record purchase (vendor, invoice_no, amount, items, invoice file) → rejects if `spent + amount > raised`; creates batch per item (qty_in); stock out to case (qty_out ≤ balance).
- Case → ALLOCATED after first purchase.
- Admin pages: "Record purchase" for a case, "Stock" table with balances.
**Done when:** overspend refused, negative stock refused, case shows ALLOCATED, ledger entries added.

## Stage 5 — Proof, OTP, closure
**Build**
- `services/proofs.py`: save upload to `/uploads`, compute SHA-256; read GPS from EXIF (Pillow); fall back to browser geolocation fields.
- OTP: coordinator clicks "Send OTP to beneficiary" → 6-digit code stored hashed; code shown in a **Simulated SMS inbox** page `/sms-inbox` (clearly labelled). Beneficiary/coordinator enters it → `otp_verified_at`.
- When photo + invoice + OTP exist → PROOF SUBMITTED. Admin "Verify & close" → VERIFIED & CLOSED; "Send back" → ALLOCATED.
**Done when:** closure is impossible without all three proofs; full flow PENDING → VERIFIED & CLOSED works.

## Stage 6 — Red flags, trail, public dashboard (the wow)
**Build**
- `services/flags.py` rules, run on each relevant event: `INVOICE_OVER_ESTIMATE` (>10%), `PHOTO_FAR_FROM_SITE` (haversine >5 km), `INVOICE_REUSED`, `DUPLICATE_BENEFICIARY` (same phone, or same village + name similarity ≥ 90 via difflib), `SELF_APPROVAL` attempt.
- Close is blocked while any flag is open; admin resolves with a note (ledger entry).
- `/trail/{contribution_id}`: step-by-step timeline with ledger hashes.
- `/` public dashboard: totals, % verified, open flags, Leaflet map of cases.
- `/ledger` verify page shows red row at the broken entry.
**Done when:** a seeded fraud case shows its flag and cannot close; editing a donation amount directly in Mongo makes Verify fail at that entry.

## Stage 7 — Demo data, deploy, rehearse
**Build**
- `scripts/seed.py --demo`: 8 cases across states, 3 donors, 2 planted frauds (photo 18 km away; duplicate beneficiary), a demo photo with known GPS.
- Deploy to Render (free) with MongoDB Atlas M0; set env vars; test QR on a phone.
- README with run steps. Record a 3-minute backup video.
**Done when:** deployed URL runs the full demo script in `01_PLAN.md` §7 in under 5 minutes.

## Optional stages (only if Stage 7 passes before Wed midnight)
8a Donor-consent reallocation + Razorpay test refunds · 8b vendor price benchmark · 8c overhead meter · 8d ledger CSV export + daily seal · 8e idle-fund alarm · 8f PDF receipts · 8g Kannada/Hindi · 8h coordinator score.
