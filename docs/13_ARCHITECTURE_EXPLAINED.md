# 13 — TrustLedger architecture, explained simply

> A teaching guide for the team: what each part is, how a click travels through the system, and why it was built this way. Read it top to bottom once, then use section 9 as a cheat sheet.

## 1. The big picture in one sentence

A **browser** talks to **one Python web server** (FastAPI). The server keeps all its data in **one database** (MongoDB). Every important action is also written into a **tamper-evident record book** (the ledger), and **add-on features** listen for events and react, without ever touching the core directly.

```mermaid
flowchart LR
  subgraph Users
    D[Donor / public<br>phone or laptop]
    C[Field coordinator<br>phone]
    A[Admin<br>laptop]
  end
  subgraph Server["FastAPI server on Render (free)"]
    MW[Middleware<br>who is logged in?]
    CORE[CORE<br>needs · donations · inventory<br>proofs · ledger · General Fund]
    BUS((Event bus))
    ADD[ADD-ONS<br>red flags · alerts · trust score<br>live wall · tracker · 80G · ...]
  end
  DB[(MongoDB Atlas<br>free M0)]
  GH[GitHub<br>nightly ledger anchor]
  D & C & A -->|HTTPS| MW --> CORE
  CORE -->|emit event| BUS --> ADD
  ADD -->|raise_flag only| CORE
  CORE <--> DB
  ADD <--> DB
  DB -.Merkle root.-> GH
```

## 2. The layers (from the screen down)

| Layer | What it is | Where in the code | Analogy |
| --- | --- | --- | --- |
| **Pages (frontend)** | HTML made on the server from Jinja2 templates, styled with Tailwind + `theme.css` / `life.css`, with a little JavaScript (maps, Live Wall, voice). No React. | `app/core/templates/`, `app/features/*/templates/`, `app/static/` | The shop counter the customer sees |
| **Routes (routers)** | One Python function per web address (`/case/TL-0001`, `/donate`, `/admin`...). They read the form, check the role, and call a service. | `app/core/*/router.py` | The counter staff who take your order |
| **Services (business rules)** | All the rules: caps, states, "can't close without proof", maths. **All money maths happens here, never in the browser.** | `app/core/*/service.py` | The manager who applies the rules |
| **Ledger** | An append-only, hash-chained log of every important action | `app/core/ledger/` | A sealed notebook with numbered, linked pages |
| **Event bus** | A tiny "notice board". Core posts "donation.paid", and any add-on that cares reacts. | `app/events.py` | A notice board in the office |
| **Add-ons** | 18 optional features, each in its own folder, switched on by `FEATURES` in `.env` | `app/features/<name>/` | Extra departments that read the notice board |
| **Database** | MongoDB collections: `users, cases, donations, purchases, stock, proofs, ledger, flags, file_blobs...` | `app/db.py` | The filing cabinet |

## 3. The core modules (`app/core/`)

| Module | Job |
| --- | --- |
| `auth` | Register and log in. bcrypt password hashes, a JWT in an HttpOnly cookie, and role checks (donor / coordinator / admin). |
| `cases` | Needs and their **state machine**: PENDING → APPROVED/FUNDING → ALLOCATED → PROOF_SUBMITTED → CLOSED (or REJECTED; "send back" returns to ALLOCATED). |
| `donations` | Payment orders, signature check, caps, receipts with a Contribution ID. Uses the demo gateway, or Razorpay if keys are set. |
| `fund` | The General Fund: gifts not tied to a need, admin shares, leftover money moved at close. |
| `inventory` | Purchases (shop bill), stock in and out by batch. Spending can't exceed what was raised. |
| `proofs` | Delivery photo, beneficiary OTP / witness / paper slip, the traffic-light review, close, spot checks. **Close is refused while a red flag is open.** |
| `witnesses` | Registered village witnesses for families without phones. |
| `ledger` | `append()`, `verify()`, and `plain.py`, which turns entries into plain sentences for the public page. |
| `trail` | The per-donation "follow my rupee" page. |
| `privacy` | Masks names and phones and rounds GPS on public pages. |
| `files.py` | Uploads. They are stored in MongoDB (`file_blobs`) online, because Render's free disk is wiped on restart. A public copy has the EXIF data (GPS) stripped. |
| `inbox.py` | The admin's single "Today" list. |
| `demo_tools.py` | Tamper demo (edit the DB behind the app's back, then Undo). |

## 4. How one click travels through the system (example: a donor pays ₹500)

1. **Browser** → `POST /donate/TL-0005/order` with the amount.
2. **Middleware** reads the login cookie and attaches the user (or a guest).
3. **Router** (`donations/router.py`) checks the form and calls the service.
4. **Service** (`donations/service.py`):
   - checks the need is approved and still funding
   - checks **₹500 ≤ remaining cap**, or refuses
   - creates an order with the gateway
5. The donor pays on the gateway page. The gateway returns `order_id`, `payment_id` and a **signature**.
6. The service **recomputes the signature** (HMAC-SHA256 with the secret). If it doesn't match, the payment is rejected. This is the same check Razorpay uses.
7. **Database:** the donation is saved as `paid`, and the need's `raised` goes up.
8. **Ledger:** `ledger.append("donation.paid", facts={amount: 500, ...})` writes a new chained entry.
9. **Event bus:** `emit("donation.paid", {...})`. Add-ons react:
   - **notify** rings the donor's bell
   - **livewall** pops the name on the projector
   - **myimpact** updates the impact card
   - **trust** recalculates on its next page view
10. **Response:** the receipt page with a QR to the trail.

Every step of the 5-step workflow follows this same pattern: **route → service (rules) → DB → ledger → event → add-ons**.

## 5. The ledger: why it's tamper-evident

Each entry holds:
- `seq`: its number
- `event`, `actor`, `case_code`, and `facts` (the important values, for example `amount: 500`)
- `prev_hash`: the previous entry's hash
- `hash` = SHA-256 of all of the above

```
#1 hash=a1b2…  ←  #2 prev=a1b2… hash=c3d4…  ←  #3 prev=c3d4… hash=e5f6…
```

**Verify** does 3 checks:
1. **Chain check:** each `prev_hash` equals the hash before it. Deleting or reordering an entry breaks the chain.
2. **Content check:** each entry's hash is recomputed. Editing an entry breaks it.
3. **Live-data check:** the latest value in the ledger must equal the live record. If someone changes `donations.amount` from 500 to 5,000 directly in MongoDB, Verify says "Database was edited at record #N". Case totals must also equal the sum of their ledgered records.

**What if an insider recomputes every hash?** Each night `scripts/anchor.py` computes a **Merkle root**, one hash that summarises all entries, and a GitHub Action commits it to the public repo. Git's history is public and timestamped, so a rewritten ledger no longer matches yesterday's published root. (Scheduled Actions run from `main`, so this needs the merge.)

**Staff signatures (Ed25519):** each staff member has a key pair, and important actions are signed. A forged or stripped signature shows up on the Signatures page. The ledger then proves both *what* happened and *who* did it.

## 6. Add-ons: the plug-in design

**The rule:** core never imports an add-on. Add-ons:
- **listen** with `@events.on("donation.paid")`
- **add UI** into named slots on core pages (`register_slot("need_form", ...)`, `trail_top`, the home card), add menu links (`register_nav`) and add tasks to Today (`register_inbox`)
- **read** core data, but **write** to core only through `raise_flag()`
- **fail safely:** every listener runs inside `try/except`. An error goes to the `feature_errors` collection and the user's request still succeeds.

`FEATURES=redflags,qr,dashboard,notify,...` in `.env` picks which ones load. With `FEATURES` empty, the core still works and its tests still pass.

| Add-on | What it does |
| --- | --- |
| `redflags` | Fraud rules: photo far (>5 km) / too old / reused (pHash), invoice reused, bill over the estimate, duplicate phone, self-approval (price flags come from `fairprice`) |
| `notify` | Bell alerts + email (Gmail SMTP, optional) at each step |
| `qr`, `tracker`, `whatsapp` | Receipt QR, animated rupee map along roads, share buttons |
| `dashboard`, `trust`, `concerns` | Public stats and map, NGO Trust Score, "Raise a concern" |
| `myimpact`, `thanks`, `savings` | Donor impact card, beneficiary thank-you, money saved |
| `voice`, `catalog`, `fairprice` | Speak a need, shared item list, fair-price check |
| `livewall` | Projector wall that updates live |
| `signatures`, `twofa` | Ed25519 staff signatures, admin 2-factor login (off in the demo) |
| `tax80g` | 80G receipts + yearly statement CSV (Form 10BD layout) |

**Why this matters:** in 48 hours, a bug in a "nice to have" feature can never break the money flow. It's also easy to explain: "a trustworthy core, plus plug-ins".

## 7. Security and privacy, layer by layer

| Threat | Defence |
| --- | --- |
| Stolen password | bcrypt hashes; optional TOTP 2-factor for admins |
| Someone calls an admin page directly | Role check on every route (RBAC); nobody approves their own need |
| Fake "payment done" | Server recomputes the HMAC signature; caps re-checked on the server |
| Insider edits the database | Ledger Verify (3 checks) + nightly public anchor + staff signatures |
| Volunteer fakes the delivery | GPS within 5 km, date check, pHash reuse check, OTP to the **family's** phone (10-minute expiry, 5 tries, only a hash stored), random spot checks |
| Over-billing | Fair-price and bill-above-market flags; spending can't exceed raised |
| Privacy leak | Public pages mask names and phones, round GPS, strip photo EXIF; originals are staff-only (DPDP Act 2023) |
| Script injection | Jinja2 auto-escapes all output; map popups escape text |

## 8. Deployment

- **Render (free web service):** runs `uvicorn app.main:app` and auto-deploys on every push to the branch. It sleeps after 15 minutes idle, so UptimeRobot pings it to keep it awake.
- **MongoDB Atlas M0 (free):** all data, including uploaded files (`FILE_STORE=db`).
- **Settings** come from environment variables (`MONGO_URL`, `JWT_SECRET`, `FEATURES`, optional Razorpay / SMTP keys). Nothing secret is in the public repo.
- **First start:** if there are no needs, the demo data seeds itself (6 needs on a 3-week timeline). To reset, drop the database and restart.
- **Cost:** ₹0.

## 9. Cheat sheet: the 6 lines to remember

1. **FastAPI + Jinja2 + MongoDB**, server-rendered, phone-first, ₹0 hosting.
2. **Route → service → DB → ledger → event → add-ons** for every action.
3. **Money rules live in the server:** caps, states, proof-before-closure, no spending beyond raised.
4. **Ledger = hash chain + live-data check + nightly Merkle anchor + Ed25519 signatures** → tamper-evident without a blockchain.
5. **Add-ons are plug-ins:** event bus + slots, `raise_flag()` is their only write to core, errors are caught, switched on by `FEATURES`.
6. **Privacy by design:** masked names, rounded GPS, EXIF stripped, staff-only originals.
