# 01 — PLAN: TrustLedger (NGO Donation & Resource Management System)

> Handoff document 1 of 3. Read this first. It holds the whole project context.
> Document 2 (`02_BUILD_STAGES.md`) says how each stage is built.
> Document 3 (`03_STATUS.md`) says what is done right now and where work stopped.
> Any AI or developer picking this up (Claude, ChatGPT, Antigravity, a teammate) should read all three before writing code.

## 1. Context

- **Event:** college community project / hackathon, track **SDG 16 (Peace, Justice and Strong Institutions)**.
- **Institution:** RNS Institute of Technology, Dept. of CSE, course 25BCBPR308. Synopsis dated 25/11/2026, screening 29/11/2026.
- **Official title:** "Direct-to-Beneficiary NGO Fund & Resource Allocation System" (deck title: "NGO Donation and Resource Management System"). Working app name: **TrustLedger**.
- **SDGs mapped:** 1 (No Poverty), 10 (Reduced Inequalities), 16 (accountable, transparent institutions).
- **Deadline:** demo on **Thursday 10 December 2026** (time assumed 10:00 AM IST, not confirmed). Build started Tuesday 8 December 2026, ~8 PM IST.
- **Hard rules from the team:**
  1. The app must fully work, end to end, live.
  2. **No paid APIs or paid keys anywhere.** Only free tiers and open source.
  3. **Payments use Razorpay in Test Mode** (free, no real money).
  4. **The workflow must be simple** and easy to explain to judges in one breath.
  5. Look: plain black-and-white, "audit-ready".
  6. Stack from the synopsis: Tailwind CSS UI, FastAPI (REST, Pydantic, RBAC), Python engine, MongoDB.

## 2. The problem (one paragraph for judges)

Once a donation enters an NGO's bank account, its trail is lost. Donors cannot see whether their money reached a real person, and nobody can prove the records were not changed later. TrustLedger makes accountability something the **software enforces**: money is locked to one approved need, nothing closes without proof, and every action is written to a tamper-evident ledger that anyone can verify.

## 3. The workflow — 5 simple steps

This is the whole app. Say it to judges exactly like this:

```
1. NEED      Field coordinator posts a need (who, what, how much, where).
2. APPROVE   Admin checks it and approves it. A funding cap is set.
3. DONATE    Donor pays through Razorpay for that exact need. Money is locked to it.
4. DELIVER   Admin buys the items; coordinator delivers and uploads proof
             (invoice + photo), and the beneficiary confirms with an OTP.
5. CLOSE     Admin verifies the proof and closes the case. The donor can see
             every rupee, and anyone can check the ledger was never altered.
```

Case states (enforced only by the Python backend, never by the UI):

```
PENDING ──approve──▶ APPROVED ──first donation──▶ FUNDING ──purchase recorded──▶ ALLOCATED
   │                                                                              │
   └──reject──▶ REJECTED                                         proof + OTP done ▼
                                    VERIFIED & CLOSED ◀──admin verifies── PROOF SUBMITTED
                                                                          │
                                                       admin sends back ──┘ (returns to ALLOCATED)
```

Synopsis states (Pending → Allocated → Proof Submitted → Verified & Closed) are all present; APPROVED/FUNDING are just "open for donations".

## 4. Roles

| Role | Can do |
| --- | --- |
| Donor | Browse approved needs, donate via Razorpay, see "my donations" and follow each rupee |
| Field Coordinator | Post needs, upload delivery proof, trigger beneficiary OTP |
| Admin | Approve/reject needs, record purchases and stock, verify proof, close cases, review red flags |
| Public (no login) | Transparency dashboard, case pages, follow-my-rupee trail by QR, verify the ledger |

Separation of duties: nobody can approve or verify a case they created.

## 5. Features

### Core (from the synopsis — must work)
1. Login with role-based access (JWT cookie, bcrypt).
2. Post a need with items, estimate, location (lat/long), beneficiary name + phone + village.
3. Admin approve/reject with funding cap.
4. Earmarked donation via **Razorpay Test Mode**; over-cap amounts rejected before checkout; donation saved only after signature verification.
5. Purchase + inventory: admin records vendor invoice; items enter stock as a batch; stock goes out to the case. Stock can never go negative; spend can never exceed money raised.
6. Proof-before-closure: invoice file + delivery photo (GPS from EXIF or browser) + beneficiary OTP. Closure is blocked until all three exist.
7. Donor "follow my rupee" view per Contribution ID.

### Standout (SDG 16 — the "wow")
| # | Feature | One-line pitch |
| --- | --- | --- |
| S1 | Tamper-evident ledger | Every action is chained with SHA-256. Press "Verify ledger": edit one number in the DB and the chain breaks in red at that entry. |
| S2 | Red flags | Automatic fraud checks: invoice over estimate >10%, photo taken >5 km from the village, reused invoice number, duplicate beneficiary, self-approval. Flagged cases cannot close without a written resolution. |
| S3 | QR follow-my-rupee | Every receipt has a QR code; scanning it shows donor → need → purchase → invoice → stock → photo → OTP confirmation, each with its ledger hash. |
| S4 | Beneficiary OTP | The beneficiary, not the coordinator, confirms delivery with a 6-digit code. SMS is simulated on screen (no paid SMS gateway) and labelled as simulated. |
| S5 | Public dashboard | No login: total raised, spent, % verified, open flags, map of cases (Leaflet + OpenStreetMap, free). |

### Impact Loop (approved by the team, 8 Dec)
| # | Feature | One-line pitch |
| --- | --- | --- |
| I1 | Impact Journey alerts | Donor is notified at each step (approved, bought, delivered, closed) with a link to the ledger proof. In-app bell + email through free Gmail SMTP (app password in `.env`). |
| I2 | My Impact page | Families helped, village pins on a map, verified amount, milestones, and a shareable QR card. |
| I3 | Beneficiary thank-you | At OTP confirmation the beneficiary can leave a short thank-you (with consent), sent to that need's donors. |
| I4 | Raise a Concern + NGO Trust Score | Anyone can raise a concern; the admin's public answer is logged to the ledger. A public Trust Score out of 100 (verified %, closure speed, open flags, unanswered concerns). |

### Technical trust features (approved by the team, 8 Dec)
| # | Feature | One-line pitch |
| --- | --- | --- |
| T1 | Nightly public anchor | A GitHub Actions job commits the ledger's Merkle root to the repo every night, so history can be proven against a public, timestamped record. |
| T2 | Personal digital signatures | Each admin/coordinator has an Ed25519 key; approvals, purchases and closures are signed, so every decision is tied to a person. |
| T3 | Photo fraud detection | Perceptual hash (`imagehash`) catches a reused delivery photo; EXIF date older than the case raises a red flag. |
| T4 | Admin 2FA | Admin login needs a TOTP code (`pyotp`, any authenticator app). |
| T5 | Privacy masking | Beneficiary names and phones are masked on public pages (e.g. "R*** K***", "98******21"), in line with India's DPDP Act 2023. |

### Stretch (only after everything above works)
Offline PWA for coordinators; "close the gap" nudge for nearly-funded needs; delivery promise date; live counter; live updates via Server-Sent Events; open data API + standalone `verify.py`; Razorpay webhooks.

### Later, only if time allows (in this order)
Donor-consent reallocation + Razorpay test refunds; vendor price benchmark; overhead meter; ledger CSV export + daily seal; idle-fund alarm; PDF receipts; Kannada/Hindi toggle; coordinator integrity score.

### Explicitly not built
Live payments, blockchain, paid SMS, paid maps, paid AI APIs, Aadhaar/government lookups, mobile app.

## 5a. Feature priorities (work strictly top-down)

Every feature has one priority tier. Finish a whole tier before starting the next. If time runs out, lower tiers are dropped without touching higher ones.

| Tier | Meaning | Deadline (IST) |
| --- | --- | --- |
| **P0 Core** | The demo breaks without it | Wed 3:00 PM |
| **P1 Wow** | The SDG 16 story for judges | Wed 8:00 PM |
| **P2 Delight** | Makes donors and judges smile | Thu 12:30 AM (freeze) |
| **P3 Stretch** | Only if everything above is done | Not planned |

| ID | Feature | Tier | Module (`app/features/...`) | Flag | Listens to / hooks into |
| --- | --- | --- | --- | --- | --- |
| C1 | Login + roles (RBAC) | P0 | `app/core/auth` | always on | core |
| C2 | Post need + admin approval | P0 | `app/core/cases` | always on | core |
| C3 | Razorpay test donations + receipt | P0 | `app/core/donations` | always on | core |
| C4 | Purchases + stock | P0 | `app/core/inventory` | always on | core |
| C5 | Proof (invoice + photo) + beneficiary OTP + closure | P0 | `app/core/proofs` | always on | core |
| S1 | Hash-chained ledger + Verify page | P0 | `app/core/ledger` | always on | core (every write) |
| S3 | QR follow-my-rupee trail | P0 | `features/trail` | `FEATURE_TRAIL` | reads donations, ledger |
| T5 | Privacy masking on public pages | P0 | `app/core/privacy` | always on | template filter |
| S2 | Red-flag rules | P1 | `features/redflags` | `FEATURE_REDFLAGS` | events + `close` guard |
| S5 | Public dashboard + map | P1 | `features/dashboard` | `FEATURE_DASHBOARD` | read-only |
| I4 | Raise a Concern + Trust Score | P1 | `features/concerns` | `FEATURE_CONCERNS` | events (writes own collection + ledger) |
| T3 | Photo fraud (perceptual hash, EXIF date) | P1 | `features/photofraud` | `FEATURE_PHOTOFRAUD` | `proof.photo_uploaded` event, raises flags |
| T2 | Staff Ed25519 signatures | P1 | `features/signatures` | `FEATURE_SIGNATURES` | `ledger.appended` event, own `signatures` collection |
| I1 | Impact Journey alerts (bell + email) | P2 | `features/notify` | `FEATURE_NOTIFY` | all case events |
| I2 | My Impact page + QR card | P2 | `features/myimpact` | `FEATURE_MYIMPACT` | read-only |
| I3 | Beneficiary thank-you | P2 | `features/thanks` | `FEATURE_THANKS` | `proof.otp_verified` event |
| T4 | Admin TOTP 2FA | P2 | `features/twofa` | `FEATURE_TWOFA` | `login` guard |
| T1 | Nightly Merkle-root anchor | P2 | `scripts/anchor.py` + GitHub Action | workflow on/off | reads ledger only |
| X* | Stretch list (§5, last table) | P3 | one folder each | one flag each | events only |

## 5b. Isolation rules (no cascading failures)

The core (P0) never imports a feature. Features plug in only through two small doors, so a broken or disabled feature can never break the 5-step flow.

1. **Folder per feature.** Each feature lives in `app/features/<name>/` with its own `router.py`, `service.py`, `templates/`, and its own MongoDB collection(s). It never writes to another feature's collection. It writes to core collections only through `ledger.append()`.
2. **Feature flag per feature.** `.env` has `FEATURE_<NAME>=1/0`. `app/features/__init__.py` loads only enabled features. Turning one off removes its pages, links and listeners and nothing else.
3. **Door 1, events (fire-and-forget).** Core calls `events.emit("case.approved", data)` etc. Features subscribe with `@events.on("case.approved")`. Every listener runs inside `try/except`; an error is logged to `feature_errors` and shown on the admin page, never raised to the core request.
4. **Door 2, guards (can block a step).** Core calls `guards.check("case.close", case)` and `guards.check("login", user)` before those steps. A guard returns a list of blocking reasons (e.g. "open red flag"). If a guard crashes, the core shows a yellow warning "check unavailable" and lets the admin decide; it never throws.
5. **Templates use slots.** Core pages have empty `{% block feature_slots %}` areas; features add widgets through a registry. A missing feature leaves the slot empty.
6. **Core event names are a fixed contract.** `case.created`, `case.approved`, `case.rejected`, `donation.paid`, `purchase.recorded`, `stock.moved`, `proof.photo_uploaded`, `proof.invoice_uploaded`, `proof.otp_verified`, `case.closed`, `case.sent_back`, `ledger.appended`. Renaming one requires updating this list in all three docs.
7. **Tests per feature.** `tests/core/` must pass with every feature flag off. Each feature has `tests/features/<name>/`. Run the core tests after any feature change.

## 6. Architecture

```
Browser (Jinja2 pages + Tailwind CDN + small JS: Razorpay Checkout, geolocation, Leaflet, Chart.js)
   │
FastAPI app  ── routers: auth, cases, donations, inventory, proofs, admin, public
   │             Pydantic models, require_role() RBAC dependency
   │
Services (pure Python): state machine, cap math, ledger.append/verify, red-flag rules, razorpay client
   │
MongoDB (Atlas M0 free tier, or local mongod)   +   /uploads folder (files, SHA-256 stored in ledger)
```

- Single FastAPI app serving HTML pages and JSON. No React (saves time, matches synopsis).
- Config in `.env` (see `.env.example`): `MONGO_URL`, `MONGO_DB`, `JWT_SECRET`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `SMTP_USER`, `SMTP_APP_PASSWORD` (optional; email is skipped if empty).
- Hosting: Render or Railway free tier; localhost is always the fallback.
- Extra free libraries: `imagehash`, `pyotp`, `cryptography` (Ed25519), `smtplib` (stdlib, Gmail SMTP). All free; Gmail needs only an app password.

### Collections
| Collection | Key fields |
| --- | --- |
| users | name, email, role (donor/coordinator/admin), password_hash |
| cases | code, title, description, beneficiary{name, phone, village}, items[{name, qty, unit_cost}], estimate, cap, raised, spent, lat, lng, state, created_by, approved_by |
| donations | contribution_id, donor_id, case_id, amount, razorpay_order_id, razorpay_payment_id, status (created/paid/failed) |
| purchases | case_id, vendor, invoice_no, amount, items, invoice_file, invoice_sha256 |
| batches | batch_id, item, qty_in, qty_out, balance, purchase_id |
| stock_moves | batch_id, case_id, direction (in/out), qty, by, at |
| proofs | case_id, photo_file, photo_sha256, photo_lat, photo_lng, otp_hash, otp_verified_at |
| ledger | seq, event, ref_id, payload, actor, at, prev_hash, hash |
| flags | case_id, rule, detail, status (open/resolved), resolution_note |
| notifications | user_id, case_id, step, message, ledger_seq, read, emailed |
| concerns | case_id, text, answer, answered_by, status |
| thanks | case_id, message, consent |
| keys | user_id, ed25519_public_key (private key encrypted at rest) |
| anchors | date, merkle_root, last_seq, commit_sha |

### Ledger rule
`hash = SHA256(prev_hash | seq | event | canonical_json(payload) | actor | at)`; genesis `prev_hash` = 64 zeros. Verify = recompute every hash **and** compare each ledger payload with the live document it describes (this is what catches a direct DB edit).

### Razorpay (Test Mode)
1. Server checks cap → creates order with `razorpay` Python SDK (amount in paise).
2. Browser opens Razorpay Checkout with the test Key ID.
3. Server verifies `HMAC_SHA256(order_id + "|" + payment_id, key_secret) == signature` → only then marks donation `paid`, updates case, writes ledger.
4. Test card: 4384 7968 2770 3274, any future expiry, any CVV, press "Success" on the mock bank page. Docs: https://razorpay.com/docs/payments/payment-gateway/web-integration/custom/test-integration

## 7. Demo script (5 minutes)
1. Problem (30 s). 2. Coordinator posts a need; admin approves, cap ₹15,000 (40 s). 3. Donor pays ₹5,000 by Razorpay test card; over-cap attempt is rejected; receipt with QR (40 s). 4. Admin records the purchase and stock (30 s). 5. Coordinator uploads photo; beneficiary enters OTP; admin tries to close a flagged case (photo 18 km away) and is blocked; closes a clean one (60 s). 6. Judge scans the QR on their phone (40 s). 7. Tamper test: change an amount in MongoDB Compass, press Verify ledger → red break; undo → green (50 s). 8. Close: "Tamper evidence like a blockchain, without the blockchain, on a stack any grassroots NGO can run" (20 s).

## 8. Risks
Venue Wi-Fi (keep localhost + backup video); EXIF GPS stripped by phones (browser geolocation fallback, seeded demo photo); Razorpay keys (test keys from dashboard Test Mode; if unavailable the app shows a clear error); scope creep (freeze 12:30 AM Thursday).
