# Admin page: Intelligence & security features

This document explains every tool in the **Intelligence & security** group of the admin sidebar (branch `frontend-lab`), plus the security protections that work in the background. For each one it covers what it is for, how it works inside the code, what the admin sees, and how to explain it to a judge.

> **One rule behind everything:** TrustLedger never accuses anyone automatically. The tools raise *signals* and *leads*. A human admin looks at the evidence and decides. Every decision is written to a tamper-evident ledger.

---

## Quick map

| Sidebar item | URL | What it answers | Writes data? |
|---|---|---|---|
| Risk review | `/admin/risk` | "Which needs should I look at first?" | No (read-only) |
| Fraud graph | `/admin/fraudgraph` | "Are different needs secretly linked?" | No (read-only) |
| Red flags | `/admin/flags` | "What did the automatic checks catch?" | Flags are raised by rules; admin resolves |
| Smart allocation | `/admin/smartfund` | "How should the General Fund be split fairly?" | No (planner only) |
| Emergency response | `/admin/emergency` | "How do we release money fast in a disaster without losing control?" | Yes, with two-admin approval |
| Ledger | `/ledger` | "Has anyone changed a record?" | No (verifies) |
| Verify anchors | `/anchors` | "Has the history been rewritten since it was published?" | No (verifies) |
| NGO Trust Index | `/ngo-index` | "How does this NGO compare on evidence?" | No (computed) |
| Tamper demo | `/admin/demo-tools` | "Show me the ledger catching a dishonest edit." | Yes, demo only, with Undo |

Code locations: each add-on lives in `app/features/<name>/` and can be switched off in the `FEATURES` setting without breaking the core app. The ledger, anchors and tamper demo are core (`app/core/ledger/`, `scripts/anchor.py`, `app/core/demo_tools.py`).

---

## 1. Risk review (`/admin/risk`)

**Purpose:** A prioritised "look here first" list for the admin. With many needs, the admin cannot inspect every one in depth, so this page ranks them by how many warning signs they have.

**How it works** (`app/features/risk/__init__.py`):

1. It reads up to 100 non-rejected needs and their purchases, delivery proofs and open flags.
2. It collects **signals** for each need from two sources:
   - **Cross-case matches** from the Fraud graph (same beneficiary phone, same invoice, same invoice file, same photo used on two needs).
   - **Open red flags** on that need (see section 3).
3. Each kind of signal has a fixed weight:

   | Signal | Points |
   |---|---|
   | Same invoice / same invoice file on another need | 30 |
   | Reused delivery photo | 25 |
   | Photo taken far from the site | 25 |
   | Same beneficiary on another need | 15 |
   | Photo older than the need | 15 |
   | Price above estimate / fair price / market | 15 |
   | Any other open flag | 10 |

4. Signals of the **same kind count once**. For example, two invoice-related signals are merged and are not added twice, so one problem cannot inflate the score.
5. Score = sum of points, capped at 100.
   - **50 or more** shows as "High".
   - **1 to 49** shows as "Review".
   - **0** shows as "No signal in scanned records".

**What the admin sees:** a ranked table. Each row shows the score, the level, and the exact evidence behind every point. Nothing is hidden in a black box.

**Important wording:** the page states that this is an *investigation priority*, **not a probability or proof of fraud**. It changes no data.

**How to say it to a judge:** "Instead of the admin guessing where to look, the system adds up concrete warning signs, shows exactly why, and puts the riskiest needs on top."

---

## 2. Fraud graph (`/admin/fraudgraph`)

**Purpose:** Fraud usually hides *between* records. One fake beneficiary might appear under two different needs, or one shop bill might be uploaded twice. The graph makes those hidden links visible.

**How it works** (`app/features/fraudgraph/__init__.py`):

- Every **need** becomes a node.
- Every piece of evidence becomes an **entity** node linked to the needs that use it:
  - beneficiary phone number (digits only)
  - coordinator who posted it
  - vendor name (normalised: lower-case, extra spaces removed)
  - vendor + invoice number
  - invoice file fingerprint (SHA-256 of the uploaded file)
  - delivery photo fingerprint (SHA-256)
  - open red flags
- Entity values are stored as short SHA-256 keys, so raw phone numbers are not exposed in the graph data.
- If a **beneficiary, invoice, invoice file or photo** is shared by **two or more needs**, it becomes a **lead**. The entity and all its needs turn red.
- A shared **vendor or coordinator is normal** (one shop serves many families), so those links are shown but never treated as leads.

**What the admin sees:**

- Counters for needs, relationships and cross-case leads.
- An interactive network drawing. Needs are amber, related entities green, leads red. It can be filtered by need, and clicking or keyboard-selecting a node shows its connections.
- A list of every lead with links to the needs involved.

**Limits (shown on the page):** the first 100 non-rejected needs and up to 500 records per evidence type. The graph is read-only and raises no new flags.

**Demo example:** in the seeded data, TL-0006 is a duplicate. It shares the beneficiary of another need, so a red lead connects them.

**How to say it to a judge:** "Each need looks fine on its own. The graph shows when two needs share the same family, bill or photo."

---

## 3. Red flags (`/admin/flags`)

**Purpose:** Automatic checks that run the moment something happens, such as a bill uploaded, a photo submitted or a need posted.

**How it works** (`app/features/redflags/`): the add-on listens to core events and calls `raise_flag()`. It cannot edit core records any other way.

| Rule | When it fires | How it's checked |
|---|---|---|
| `INVOICE_OVER_ESTIMATE` | Bills total more than 5% above the approved estimate | Sum of purchases vs estimate (the core already blocks spending above estimate + 10%) |
| `INVOICE_REUSED` | Same invoice number, or the exact same invoice file, already used on another need | Invoice no. + vendor match, and SHA-256 file match |
| `PHOTO_FAR_FROM_SITE` | Delivery photo GPS is more than **5 km** from the need's location | Haversine distance between photo GPS and need location |
| `PHOTO_TOO_OLD` | Photo was taken **before** the need was even posted | EXIF date (read as IST) vs need creation time |
| `PHOTO_REUSED` | Photo looks the same as one used before, even if resized or recompressed | **Perceptual hash** (imagehash pHash), difference of 5/64 or less |
| `DUPLICATE_BENEFICIARY` | Same phone as another need, or a 90%+ similar name in the same village | Exact phone match + `difflib` name similarity |
| `SELF_APPROVAL` | A staff member tried to approve a need they posted | Raised when the core blocks the self-approval |

The core proof workflow can also raise:

- `LOW_PROOF`, when the beneficiary could only sign a paper slip;
- `SPOT_CHECK_PROBLEM`, from the random 1-in-10 spot checks.

**Effect:**

- Every admin page shows a red banner with the open-flag count.
- **A need with an open flag cannot be closed.**
- Flagged needs are excluded from auto-approval and from Smart allocation.
- The admin resolves each flag with a note. When the signatures add-on is on, that note is signed and ledgered.

**How to say it to a judge:** "The checks run instantly and automatically, but they only block closure. A person still decides, so honest people aren't punished by a false alarm."

---

## 4. Smart allocation (`/admin/smartfund`)

**Purpose:** Donors can give to the **General Fund** ("where it's needed most"). This page suggests a fair, explainable way to split that money across approved needs.

**How it works** (`app/features/smartfund/__init__.py`):

- It considers only needs that are **Approved / Funding** and still have a funding gap.
- It **holds back** (lists separately with the reason):
  - needs posted by the current admin (**separation of duties**);
  - needs with an **open flag**.
- Each remaining need gets a score out of 100 from three transparent parts:
  - **Waiting time:** up to 45 points (full points after 30 days waiting).
  - **Unmet share:** up to 35 points (how much of the need is still unfunded).
  - **Completion:** up to 20 points (how close it is to being fully funded).
- Needs are sorted by score. The fund balance is handed out in that order, never more than each need's gap.
- It deliberately **does not guess urgency from personal details** like caste, religion or gender, because no verified urgency field exists.

**What the admin sees:** a table with each need's score broken into its three parts, the recommended amount, and the money left over. The page **only recommends**. The admin makes the actual allocation in the General Fund page, which is ledgered.

**How to say it to a judge:** "The fund is shared by a formula anyone can check, not by favouritism, and an admin can never route money to their own need."

---

## 5. Emergency response (`/admin/emergency`)

**Purpose:** In a flood or fire, money must move fast. Fast must not mean unchecked, so this desk keeps strong controls while shortening the path.

**How it works** (`app/features/emergency/__init__.py`), in three steps with **two different admins**:

1. **Report.** Admin A links an approved relief need and enters:
   - an official reference, disaster type and district, which must match the reference list;
   - the number of families affected and the amount;
   - a description;
   - an evidence photo. It must be a real JPEG/PNG/WEBP under 4 MB. Its SHA-256 must not match any existing proof or bill, which blocks recycled images.

   This step is recorded on the ledger.
2. **Independent review.** **Admin B** (the system refuses the same admin) approves or rejects, with a written evidence note. This is also ledgered.
3. **Release.** An admin who did **not** report it and did **not** create the need authorises release.
   - Release is refused if the need has any open flag.
   - The amount is the smallest of: the request, the need's gap and the General Fund balance.
   - The money moves through the normal General Fund allocation, so every rupee is still traceable.
   - The alert is "claimed" before the money moves, so a double click cannot pay twice.
   - If anything fails midway, the alert goes to `RECONCILE_REQUIRED` and is **never auto-retried**.

**Honest labelling:** the official references are **simulated** ("Fictional relief office"). The desk only works when `DEMO_TOOLS` is on and payments are in demo mode. No real government or bank system is claimed.

**How to say it to a judge:** "Emergency money is fast but never single-handed: one admin reports, a second verifies, a third releases, and it's all on the ledger."

---

## 6. Ledger and Verify (`/ledger`)

**Purpose:** The heart of the system. It is a public record book that **cannot be secretly edited**.

**How it works** (`app/core/ledger/service.py`):

- Every important action is appended as a numbered entry:
  - a need approved, a donation paid, a bill recorded;
  - proof submitted, a need closed, a flag resolved;
  - fund moves and emergency steps.
- Each entry's hash is `SHA-256(previous hash | number | event | data | actor | time)`. Changing any old entry breaks every hash after it, like a chain of seals.
- Each entry also stores **facts**: values that must never change, such as a donation's amount.

Pressing **Verify** runs these checks:

1. It recomputes the whole chain and reports any broken link, edited entry or missing number.
2. It compares the recorded facts with the live database. If someone edits a donation amount directly in MongoDB, Verify names the exact record and field.
3. It reconciles totals:
   - each need's *raised* must equal its paid donations (minus leftovers moved to the General Fund);
   - each need's *spent* must equal its bills;
   - the General Fund must balance;
   - every stock batch's balance must equal stock in minus stock out.

**Privacy:**

- Staff see full details.
- The public sees only amounts, hashes and plain-language descriptions.
- Names and phones are masked under India's DPDP Act. On public pages a failure says only "Integrity discrepancy".

**How to say it to a judge:** "Anyone can press Verify. If even one rupee was changed behind the app's back, it turns red and points to the exact line."

---

## 7. Verify anchors (`/anchors`)

**Purpose:** The ledger proves records weren't edited. But a very powerful insider could rebuild the **entire** chain with new hashes. Anchors stop that.

**How it works** (`scripts/anchor.py`, `verify.py`, `.github/workflows` nightly job):

- Every night at **00:00 IST** a GitHub Action computes the **Merkle root**, a single fingerprint of every ledger hash. It commits that root to the public GitHub repo as `anchors/YYYY-MM-DD-….json`.
- Git history is public and timestamped. Once published, that day's fingerprint can't be quietly changed.
- `/anchors` re-checks every anchor file against the live ledger and shows ✓ or ✗.
- `/api/anchors/<file>/proof/<n>` gives a **Merkle inclusion proof** that entry *n* is part of an anchored day. It can be checked offline with `verify.py` or the browser `merkle-verifier.js`, without trusting our server.
- Only hashes are published. No names, emails or beneficiary data are included.
- The script refuses to anchor an empty, broken or temporary (in-memory demo) ledger.

**How to say it to a judge:** "Every night we publish a fingerprint of the whole record book on GitHub. Even if someone rebuilt our database, yesterday's public fingerprint would no longer match."

---

## 8. NGO Trust Index (`/ngo-index`)

**Purpose:** A benchmark that scores an NGO on **evidence, not marketing**.

**How it works** (`app/features/ngoindex/__init__.py`): the same policy is applied to every NGO.

| Part | Max | Measures |
|---|---|---|
| Verified vs overdue spending | 40 | Money in closed (proven) needs vs money spent but not proven for 14+ days |
| Delivery speed | 20 | Median days from approval to closure |
| Open warning burden | 20 | Open flags per active need (normalised, so big NGOs aren't punished for size) |
| Overdue public concerns | 20 | Donor concerns left unanswered for 7+ days, per need |

- **Confidence** depends on how many needs are closed: Insufficient (<10), Low (<30), Moderate (<100), High.
- An NGO is only **rankable** with at least 10 closed needs **and** a ledger that passes Verify.
- The live NGO is compared with four clearly labelled **fictional** demo NGOs, generated from synthetic case data rather than hard-coded scores.
- It is also available as open data at `/api/ngo-index`.

**How to say it to a judge:** "Trust is earned from proof: delivered on time, few warnings, concerns answered, ledger intact. A new NGO honestly shows 'not enough data yet'."

---

## 9. Tamper demo (`/admin/demo-tools`)

**Purpose:** A live, safe way to *show* the ledger catching a dishonest insider.

**How it works** (`app/core/demo_tools.py`):

- **Tamper with a donation:** multiplies the oldest paid donation's amount by 10 **directly in the database**, bypassing the app, the way a corrupt insider would. You are taken to the Ledger with Verify run, which turns red and names the edited field.
- **Tamper with the ledger:** edits an old approval entry. Verify reports the entry whose hash no longer matches.
- **Undo** restores the original values. Verify is green again.
- Only one tamper at a time. It works only when `DEMO_TOOLS=true`; otherwise the page returns "Not found". It must be off in a real deployment.

**How to say it to a judge:** Press Tamper, show red, press Undo, show green. This is the strongest 30 seconds of the demo.

---

## 10. Background security protections (not separate menu items)

These protect the admin area all the time:

- **Admin two-factor login** (`twofa` add-on): after the password, admins enter a 6-digit code from any authenticator app (TOTP via pyotp, free and offline). The first login shows a QR code to set it up.
- **Personal digital signatures** (`signatures` add-on): each staff member has an Ed25519 key pair. The following are signed over the ledger entry's hash, so every decision is provably tied to one person:
  - approvals and rejections;
  - purchases and closures;
  - send-backs and flag resolutions;
  - OTP verifications and photo uploads.

  Private keys are stored encrypted.
- **Separation of duties:**
  - nobody can approve their own need (the attempt is blocked, ledgered and flagged);
  - Smart allocation and Emergency release exclude the admin's own needs;
  - emergency review and release need different admins.
- **Spending caps:** a need's cap can't exceed its estimate by more than 10%, and spending above the cap is blocked.
- **Proof before closure:** a need closes only with bills, a geo-tagged photo and the beneficiary's acknowledgement (OTP, witness OTP or a paper slip, which raises `LOW_PROOF`), and with **no open flags**. One in ten needs gets a random spot check.
- **Safe auto-approval:** only small needs are auto-approved, only when the coordinator has no open flags and the beneficiary isn't duplicated. It can be undone within 24 hours.
- **Privacy masking (DPDP Act 2023):** public pages never show full beneficiary names or phone numbers.
- **Role-based access:** every admin route checks `require_role("admin")`. Coordinators and donors get a 403.

---

## Suggested 2-minute judge walkthrough

1. **Red flags:** "These were caught automatically: a far-away photo on TL-0003 and a duplicate beneficiary on TL-0006."
2. **Fraud graph:** click TL-0006 and show the red link to the other need with the same family.
3. **Risk review:** "The system ranks where I should look first, with the reasons."
4. **Tamper demo:** tamper with a donation, Verify turns red, Undo, Verify turns green.
5. **Verify anchors:** "Each night's fingerprint is public on GitHub, so even a full rebuild would be caught."
6. **Smart allocation:** "General Fund money is split by a formula, never to my own need."

---

## What is simulated (be honest if asked)

- Emergency official references are fictional, and the desk is demo-only.
- The four comparison NGOs in the Trust Index are fictional.
- Payments run in demo mode (no live Razorpay keys).
- Anchors are only published from a real (Atlas) database. The in-memory demo database is never anchored.
