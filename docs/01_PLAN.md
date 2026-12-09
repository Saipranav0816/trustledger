# 01 — PLAN: TrustLedger (NGO Donation & Resource Management System)

> Handoff document 1 of 3. Read this first. It holds the whole project context.
> Document 2 (`02_BUILD_STAGES.md`) says how each stage is built.
> Document 3 (`03_STATUS.md`) says what is done right now and where work stopped.
> Document 4 (`04_MOCKS_AND_CONFIG.md`) lists every mock/demo stand-in and how to switch it to real.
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
  3. **Payments use Razorpay in Test Mode** (free, no real money). Update 8 Dec: the team cannot get Razorpay keys (onboarding needs a PAN), so the app uses a clearly labelled built-in **demo payment gateway** when no keys are set; Razorpay switches on automatically if keys are added later.
  4. **The workflow must be simple** and easy to explain to judges in one breath.
  5. Look: plain black-and-white, "audit-ready".
  6. Stack from the synopsis: Tailwind CSS UI, FastAPI (REST, Pydantic, RBAC), Python engine, MongoDB.

## 2. The problem (one paragraph for judges)

Once a donation enters an NGO's bank account, its trail is lost. Donors cannot see whether their money reached a real person, and nobody can prove the records were not changed later. TrustLedger makes accountability something the **software enforces**: money is locked to one approved need, nothing closes without proof, and every action is written to a tamper-evident ledger that anyone can verify.

## 3. The workflow — 5 simple steps

This is the whole app. Say it to judges exactly like this:

```
1. NEED      Field coordinator posts a need (who, what, how much, where).
             They can just say it (Kannada / Hindi / English); prices are checked
             against market rates while they type.
2. APPROVE   Admin checks it and approves it. A funding cap is set.
3. DONATE    Donor pays for that exact need, and the money is locked to it.
             Can't choose? "Give where it's needed most" puts it in the General
             Fund; an admin then locks it to approved needs, and the donor can
             follow every share.
4. DELIVER   Admin buys the items; coordinator delivers and uploads proof
             (invoice + photo), and the beneficiary confirms with an OTP.
             No phone? The code goes to a registered village witness; as a last
             resort a paper thumb-print slip, which an admin must check by call/visit.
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

### Team's own ideas (approved 9 Dec, built 9 Dec as add-ons)
| # | Feature | One-line pitch |
| --- | --- | --- |
| F1 | Voice need entry | The coordinator taps the mic and says the need in Kannada, Hindi or English; the form fills itself for review (free browser Web Speech API). |
| F2 | Addable village items | One shared item list with reference prices; a coordinator proposes a new item, an admin approves it once in Today, then everyone can use it. |
| F3 | Fair-price check | An offline snapshot of market prices predicts the fair cost of food items; 20% or more above market raises a yellow flag. Plain lookup, not AI. |
| F4 | Live Wall | Projector page with a QR; judges give ₹100 from their phones and their name, a map pin and the new ledger hash pop up within ~2 s. |
| F5 | Rupee tracker | The receipt QR shows an animated map: donor → NGO → vendor → village, each stop stamped with its proof and ledger hash. |
| F6 | WhatsApp share | One-tap share buttons (wa.me links) on needs, receipts, trails and delivery proof. |
| F8 | General Fund (core, 9 Dec) | "Give where it's needed most": the donor gives without picking a need; an admin shares the pool to approved needs (oldest gifts first, never above a need's cap, never to a need the admin posted). Each share is a normal locked gift on that need, so the donor's receipt lists every share with its own trail and map. Money waiting more than `FUND_IDLE_DAYS` (3) turns red in Today; the pool shows on the dashboard. When a need closes under budget, the leftover moves into the General Fund automatically (on the ledger, donors told), and every page shows the money saved. |
| F7 | 80G receipts + yearly statement | Printable 80G receipt per donation (donor PAN saved once) and a one-click yearly donation statement CSV in the Form 10BD layout (Form No. 113 under the Income-tax Act, 2025). |

### Stretch (only after everything above works)
Offline PWA for coordinators; "close the gap" nudge for nearly-funded needs; delivery promise date; live counter; live updates via Server-Sent Events; open data API + standalone `verify.py`; Razorpay webhooks.

### Later, only if time allows (in this order)
Donor-consent reallocation + Razorpay test refunds; vendor price benchmark; overhead meter; ledger CSV export (the daily seal is already done by the nightly anchor, T1); idle-fund alarm; PDF receipts; Kannada/Hindi toggle; coordinator integrity score.

### Explicitly not built
Live payments, blockchain, paid SMS, paid maps, paid AI APIs, Aadhaar/government lookups, mobile app, live government price API (a bundled price snapshot is used instead).

## 5a. Feature priorities (work strictly top-down)

Every feature has one tier. Finish a whole tier before starting the next. If time runs out, lower tiers are dropped without touching higher ones.

| Tier | Meaning | Stages | Deadline (IST) |
| --- | --- | --- | --- |
| **P0 Core** | The demo breaks without it | 1 to 5 | Wed 3:00 PM |
| **P1 Wow** | The SDG 16 story for judges | 6 | Wed 8:00 PM |
| **P2 Delight** | Donor and judge delight | 7 | Wed 11:00 PM |
| **P3 Polish** | Nice extras | 7 (end) | Thu 12:30 AM (freeze) |
| **Stretch** | Only if everything above is done | 9 | Not planned |

| ID | Feature | Tier | Lives in | Touch point with core |
| --- | --- | --- | --- | --- |
| C1 | Login + roles (RBAC) | P0 | `app/core/auth` | core |
| C2 | Post need + admin approval with cap | P0 | `app/core/cases` | core |
| C3 | Razorpay test donation (cap check + signature check) | P0 | `app/core/donations` | core |
| C4 | Purchases + stock | P0 | `app/core/inventory` | core |
| C5 | Proof before closure (invoice, GPS photo, beneficiary OTP) | P0 | `app/core/proofs` | core |
| S1 | Tamper-evident ledger + Verify page | P0 | `app/core/ledger` | core |
| C6 | Follow-my-rupee page `/trail/{contribution_id}` | P0 | `app/core/trail` | core |
| T5 | Privacy masking on public pages | P0 | `app/core/privacy` | built into core templates |
| S2 | Red flags (incl. reused-photo check T3 and EXIF date) | P1 | `app/features/redflags` | listens to events; writes only via `raise_flag()`; closure blocked while a flag is open |
| S3 | QR code on the receipt (opens the trail page) | P1 | `app/features/qr` | page slot on receipt |
| S5 | Public dashboard + map | P1 | `app/features/dashboard` | read-only |
| I1 | Impact Journey alerts (bell + Gmail SMTP email) | P1 | `app/features/notify` | listens to events |
| T1 | Daily public anchor of ledger Merkle root | P1 | `scripts/anchor.py` + GitHub Action | reads ledger only |
| I2 | My Impact page + share card | P2 | `app/features/myimpact` | read-only |
| I4 | Raise a Concern + NGO Trust Score | P2 | `app/features/concerns`, `app/features/trust` | own collections; Trust Score omits the concerns metric if concerns is off |
| T2 | Per-person Ed25519 signatures | P2 | `app/features/signatures` | optional `sig` field on ledger entries (outside the hash); Verify skips signatures if off |
| I3 | Beneficiary thank-you | P3 | `app/features/thanks` | listens to `proof.otp_verified` |
| T4 | Admin 2FA (TOTP) | P3 | `app/features/twofa` | optional extra login step |
| F1 | Voice need entry | P4 Team ideas | `app/features/voice` | slot `need_form`; fills the form in the browser, saves nothing |
| F2 | Addable village items | P4 | `app/features/catalog` | own `catalog_items`; slot `need_form`; Today task via `register_inbox()` |
| F3 | Fair-price check | P4 | `app/features/fairprice` | listens to `case.created`, `purchase.recorded`; writes only via `raise_flag()` |
| F4 | Live Wall | P4 | `app/features/livewall` | uses core `create_user` / `create_order` like a browser would; own `wall_guests` |
| F5 | Rupee tracker | P4 | `app/features/tracker` | read-only; slots `trail_top`, `receipt` |
| F6 | WhatsApp share | P4 | `app/features/whatsapp` | slots only |
| F7 | 80G receipts + 10BD/113 export | P4 | `app/features/tax80g` | own `tax_profiles`; reads donations; ledger event `tax.statement_exported` |
| X* | Everything in the stretch list (§5) | Stretch | one folder each | events only |

## 5b. Isolation rules (no cascading failures)

The core never knows the add-ons exist. A broken or switched-off add-on can never break the 5-step flow.

1. **Core emits events, add-ons listen.** Core calls `events.emit("case.approved", data)`; add-ons subscribe with `@events.on(...)`. Core never imports anything from `app/features/`.
2. **One folder per add-on.** `app/features/<name>/` holds its own routes, pages (templates) and MongoDB collection(s). Add-ons never import each other.
3. **Add-ons read core data but never write it.** Exceptions: add-ons may append their OWN audit events to the ledger with `ledger.append()` (e.g. `concern.raised`), and the signatures add-on fills the optional `sig` field. The main exception is `raise_flag(case_id, rule, detail)`, a core function that writes a flag and a ledger entry. Closure checks for open flags, so red flags can block a case without touching core code.
4. **Switch each add-on on or off** with one line in `.env`: `FEATURES=redflags,qr,dashboard,notify,myimpact,concerns,trust,signatures,thanks,voice,catalog,fairprice,livewall,tracker,whatsapp,tax80g` (add `twofa` for admin 2FA). Missing names are not loaded; their links and page slots disappear.
5. **Errors are caught.** Every event handler runs in `try/except`; errors are logged to a `feature_errors` collection and shown on the admin page, never raised into a core request.
6. **Optional touch points only.** Signatures are an optional `sig` field on ledger entries, not part of the hash, and Verify skips them when the feature is off. 2FA is an optional step after password login. Trust Score leaves out the concerns metric if concerns is off. Page slots (`{{ slot('name') }}`, e.g. `need_form` inside the need form, `trail_top` on the trail page) stay empty without their add-on. Add-ons can add tasks to the admin's Today inbox with `register_inbox(fn)`; a failing provider is skipped.
7. **Fixed event names (contract)** (`proof.otp_verified` fires for any delivery confirmation; `data.method` = beneficiary / witness / paper): `case.created`, `case.approved`, `case.rejected`, `donation.paid`, `purchase.recorded`, `stock.moved`, `proof.photo_uploaded`, `proof.invoice_uploaded`, `proof.otp_verified`, `case.closed`, `case.sent_back`, `ledger.appended`. Changing one means updating all three docs.
8. **Tests.** `tests/core/` must pass with `FEATURES=` empty. Each add-on has `tests/features/<name>/`. Run core tests after every add-on change.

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

## 7. Demo script (5 minutes) — click-by-click version in `05_DEMO_SCRIPT.md`
1. Problem (30 s). 2. Coordinator posts a need; admin approves, cap ₹15,000 (40 s). 3. Donor pays ₹5,000 by Razorpay test card; over-cap attempt is rejected; receipt with QR (40 s). 4. Admin records the purchase and stock (30 s). 5. Coordinator uploads photo; beneficiary enters OTP; admin tries to close a flagged case (photo 18 km away) and is blocked; closes a clean one (60 s). 6. Judge scans the QR on their phone (40 s). 7. Tamper test: change an amount in MongoDB Compass, press Verify ledger → red break; undo → green (50 s). 8. Close: "Tamper evidence like a blockchain, without the blockchain, on a stack any grassroots NGO can run" (20 s).

## 8. Risks
Venue Wi-Fi (keep localhost + backup video); EXIF GPS stripped by phones (browser geolocation fallback, seeded demo photo); Razorpay keys (test keys from dashboard Test Mode; if unavailable the app shows a clear error); scope creep (freeze 12:30 AM Thursday).

## 9. An ideal case, end to end (every feature, in simple words)

One family, one need, from the village to the tax receipt. Names are examples.

1. **The coordinator says the need.** Kiran, a field coordinator, visits Lakshmi in Hosahalli. On "Post a need" Kiran picks Kannada, taps 🎤 and says: "ಹೆಸರು Lakshmi, phone 98765 43210, Hosahalli ಗ್ರಾಮ, 25 ಕೆಜಿ ಅಕ್ಕಿ, 5 ಕೆಜಿ ಬೇಳೆ ಮತ್ತು 2 ಲೀಟರ್ ಎಣ್ಣೆ" (voice, F1). The name, phone, village and three item rows fill in by themselves. Prices come from the shared item list (F2). Lakshmi also needs a mosquito net, which is not on the list, so Kiran proposes "Mosquito net, ₹250" on the Items page.
2. **The price is checked while typing.** The fair-price box (F3) says rice is fair at ₹45/kg and Kiran's ₹50 is within range. Had Kiran typed ₹70, it would show "+56%" and the need would get a yellow ABOVE_FAIR_PRICE flag for the admin. Kiran presses "Use my location" and posts. The need is written to the ledger and Kiran's signature is attached (T2).
3. **The admin approves in one place.** Asha opens Today. Two tasks: "New village item to approve" (the mosquito net, approved in one click and now usable by every coordinator) and "Approve need" with a green light: not Asha's own need, no duplicate phone, no open flags (S2). Asha approves with a cap. Nobody can approve a need they posted.
4. **People donate, live.** On stage the Live Wall (F4) is on the projector. A judge scans the QR, types "Anita" and gives ₹100 on the demo payment screen. Within two seconds "Anita ₹100" pops up with a pin on Hosahalli and the new ledger hash. Divya, a regular donor, gives the rest from the need page. Every payment's signature is checked, the money is locked to this need, and over-cap gifts are refused. Divya shares the need on WhatsApp (F6) to bring in friends. Arjun doesn't want to pick a family, so he presses "Give where it's needed most" and gives ₹3,000 to the General Fund (F8). Asha sees "Share the General Fund" in Today, opens it, and the page marks Lakshmi's need as "Closest to fully funded". She locks the last ₹600 to it. Arjun gets an alert ("The NGO locked ₹600 of your General Fund gift to TL-…"), and his receipt now lists that share with its own trail. The other ₹2,400 waits for the next need. If it waits more than 3 days, it turns red in Today.
5. **Receipts.** Each donor gets a receipt with a Contribution ID and a QR (S3). Divya saved her PAN once, so "80G tax receipt" gives a printable receipt with the NGO's 80G number and the amount in words (F7). Divya's bell 🔔 shows each step as it happens (I1).
6. **Buying.** Funding is complete, so Today shows "Buy items". Asha records the shop bill (invoice photo + amount). The ledger stores the invoice's fingerprint, and stock moves in by batch. The fair-price check compares the bill with market prices (BILL_ABOVE_MARKET if 20% or more above). Spending more than was donated is blocked.
7. **Delivery with proof.** Kiran delivers and takes a photo. GPS and date are checked against the village (PHOTO_FAR, PHOTO_TOO_OLD, and PHOTO_REUSED for a recycled photo). Lakshmi gets a one-time code by SMS (simulated) and reads it out. With no phone, a village witness gets the code; as a last resort there is a paper slip with a yellow flag. With her consent, Lakshmi leaves a thank-you that goes to every donor (I3).
8. **Close.** The case shows all green in Today, and Asha presses "Verify & close", or "Close all clean" for many cases at once. The shop bill came to ₹300 less than planned, so the need page shows "₹300 saved". At close those ₹300 move into the General Fund for the next family, and Divya is told. One case in ten is picked for a random phone or visit spot check.
9. **Anyone can follow and check.** Divya scans her receipt QR. The rupee tracker (F5) animates ₹ from her, to the NGO, to the shop, to Hosahalli, with each stop showing its proof and ledger hash, and the full trail below. Anyone can press "Verify ledger": a database edit shows red at the exact entry. Each night the ledger's Merkle root is published on GitHub (T1). Names and phones are masked on public pages (T5). The public dashboard, Trust Score and "Raise a concern" box keep the NGO answerable (I4). My Impact gives Divya a shareable card (I2).
10. **Year end.** Asha opens "Tax (80G)" and downloads the year's donation statement CSV in the Form 10BD layout (now Form No. 113), ready for the accountant. The export itself is written to the ledger.

