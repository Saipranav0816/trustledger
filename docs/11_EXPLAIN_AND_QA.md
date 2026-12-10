# 11 — How to explain TrustLedger, and the technical questions to expect

> For the team on demo day. The click-by-click demo is `05_DEMO_SCRIPT.md`; this page is **what to say and why**, plus the answers to the questions judges are likely to ask. Logins: admin `admin@demo.org`, coordinator `coord@demo.org`, donor `donor@demo.org` (password as in `07_DEPLOY_GUIDE.md`).

## 1. The 30-second pitch (say this first)

"When you donate to an NGO, your money disappears into one big pot. You never learn which family it helped, and nothing stops it being spent on something else. **TrustLedger locks every rupee to one real, approved need, and the need cannot close until there is proof: the shop bill, a geo-tagged photo, and a code that the family itself confirms.** Every step is written into a public record book that anyone can check for tampering. It's built on a free, open-source stack, so any small NGO can run it. That's SDG 16: accountable, transparent institutions."

## 2. The ideal case in 5 steps (one family, start to finish)

Tell it as one story. Point at the screen for each step. The demo data already has a need at every stage, so you never have to wait.

| Step | What happens | What to stress | Shown with |
| --- | --- | --- | --- |
| **1. Need** | The field coordinator visits a family and *speaks* the need (Kannada, Hindi or English). The form fills itself, prices are checked against fair market prices, and the GPS location is attached. | "Built for a field worker on a cheap phone, not an office." Over-priced items get a yellow flag automatically. | Coordinator → Post a need → 🎤 |
| **2. Approve** | The admin sees it in one "Today" inbox with a traffic light. Duplicates are caught (TL-0006 has the same phone as TL-0001). Nobody can approve their own need. | "Checks a human would forget, done by the software." | Admin → Today |
| **3. Donate** | A donor gives to that exact need, or to the General Fund, which the admin then locks to needs. The money is locked and capped. The donor gets a receipt with a QR. | "Your ₹100 can only ever be spent on this family." Live Wall: the judge's own name pops up. | `/wall`, judge's phone, TL-0005 |
| **4. Deliver** | The NGO buys (the bill is stored), and the coordinator delivers and takes a photo. The **family** reads out a one-time code sent to their phone. With no phone, a village witness gets the code, or as a last resort a paper slip that is flagged for checking. | "Proof comes from the family, not from the volunteer." | TL-0004 (delivered live at the venue) |
| **5. Close** | The admin sees all-green proof and closes it. Red cases are blocked: TL-0003's photo was taken ~18 km away. Money left over (₹300 on TL-0001) moves to the General Fund for the next family, and the donor is told. | "Fraud is stopped by the system. Clean cases close in one click." | TL-0003 (blocked), TL-0002 (close live) |

**Then the trust layer, which sets us apart:** the donor scans the receipt QR and watches the rupee travel from donor to NGO to shop to village, with proof at every stop. Then do the **Tamper demo**: edit the database behind the app's back and the record book turns red at the exact entry. Undo, and it's green again.

## 3. What to stress, and what to be careful about

**Stress these, because they are our strongest points:**
1. **Earmarking + proof-before-closure.** Money is locked to a need, and a need can't close without 3 proofs. This is the core idea; keep coming back to it.
2. **Tamper-evident ledger** (hash chain + nightly public anchor). "Like a blockchain's tamper-evidence, without the cost of a blockchain."
3. **Fraud caught automatically:** far-away or reused photos, duplicate beneficiaries, inflated prices, overdue proof. Show one red case live.
4. **The family confirms**, with a ladder for families without phones (witness, then paper). This is the realistic-India part.
5. **Privacy (DPDP Act 2023):** names and phones are masked on public pages, GPS is rounded, and photo metadata is stripped.
6. **NGO Trust Score:** it helps donors choose an NGO, and it pushes NGOs to prove spending on time, answer public questions and keep red flags at zero.
7. **Zero cost, open source.** Any grassroots NGO can run it.

**Be honest about these.** Judges respect it, and getting caught overclaiming hurts:
- **Payments are a demo gateway**, labelled on screen. It uses the same signature check as Razorpay, and real Razorpay switches on when an NGO adds its keys. We had no PAN to get test keys.
- **SMS is simulated** (an on-screen SMS inbox). A real SMS provider plugs into one function.
- **Fair prices are a labelled sample snapshot** of market prices, not a live government feed.
- The **NGO's 80G number and PAN are sample values**.
- **There is no real bank or government integration.** Say "designed to plug in", not "integrated".
- Demo photos and bills are **illustrations**, marked as such.

**Don't say:** "blockchain", "AI detects fraud" (they are clear rules), or "100% fraud-proof". **Say:** "tamper-evident", "rule-based red flags", and "makes fraud visible and blocks closure".

## 4. Who says what (suggested split for 4 people)

- **Saipranav (leader):** the pitch, the problem, and the closing line. Handles the questions on why it matters.
- **Person 2:** steps 1–2 (coordinator and admin).
- **Person 3:** step 3 with the Live Wall and the judge's donation, then the rupee tracker.
- **Person 4:** steps 4–5, the red case, and the tamper demo. Handles the technical questions.

## 5. Technical questions judges may ask (with short answers)

**Architecture**
1. *What's the stack?* FastAPI (Python) with server-rendered Jinja2 pages, Tailwind CSS, and MongoDB (Atlas free tier), hosted on Render's free plan. Pydantic validates input, and there are 108 automated tests plus a 63-step end-to-end check.
2. *Why not React?* Server-rendered pages are fast on cheap phones and slow networks, have fewer moving parts, and were quicker to build safely in 48 hours.
3. *How is it structured?* There is a small **core** (needs, donations, inventory, proofs, ledger), and every extra feature is a **plug-in add-on** (`app/features/<name>`), switched on with `FEATURES` in `.env`. The core sends events, and add-ons listen. If an add-on crashes, the error is caught and the core keeps working. The core tests pass with all add-ons switched off.
4. *Why MongoDB?* Needs, proofs and ledger entries are documents of different shapes. The free Atlas tier works, and uploaded files are stored there too, because Render's free disk is wiped on restart.

**The ledger and security**

5. *How does the ledger detect tampering?* Every entry stores the SHA-256 hash of its own content plus the previous entry's hash, which makes a chain. "Verify" recomputes the whole chain and also re-checks each entry against the live record (for example, the donation amount). Change one number in the database and the chain breaks at that exact entry.
6. *Couldn't an insider recompute all the hashes?* That's why there is a **nightly anchor**: the Merkle root of the whole ledger is committed to the public GitHub repo by a GitHub Action, so git's timestamped history proves what the ledger looked like each day. Rewriting history then no longer matches the published root. (Scheduled Actions run from the `main` branch, so this starts once we merge.)
7. *Is this a blockchain?* No. It gives the same tamper-evidence without mining, fees or crypto, and it is verifiable by anyone with the public anchors.
8. *How do you know who did what?* Each staff member has an Ed25519 signing key. Key actions are signed, and the signatures page verifies them. Stripping or forging a signature shows up.
9. *Logins and roles?* Passwords are hashed with bcrypt. Sessions use a signed JWT (HS256) in an HttpOnly cookie. Role checks on every route (donor / coordinator / admin) give role-based access control (RBAC). There is also a TOTP 2-factor login add-on for admins (`twofa`, pyotp, works with Google Authenticator). It is switched off in the demo so logins stay quick; add it to `FEATURES` to turn it on.
10. *How is the payment verified?* The gateway returns a signature (HMAC-SHA256 over order ID + payment ID with the secret), and the server recomputes it before marking a donation paid. This is the same method as Razorpay. Caps are re-checked on the server, so over-funding is refused.

**Fraud checks**

11. *How do you catch a fake delivery photo?* The GPS in the photo's EXIF data must be within 5 km of the beneficiary's village (haversine distance). The photo date must be recent. A perceptual hash (pHash, `imagehash`) catches a photo reused from another case, even if it was resized or recompressed (distance of 5 or less = reuse).
12. *What if the volunteer just enters the OTP themselves?* The code goes to the **beneficiary's** phone, expires in 10 minutes, and allows 5 tries. Only a hash of it is stored. Duplicate phones across needs are flagged. One case in ten is also randomly picked for a spot check.
13. *What about families with no phone?* There is a proof ladder: a family member's phone, then a registered village witness's phone, then a signed or thumb-printed paper slip, which gets a "low proof" flag that an admin must review.
14. *How are prices checked?* There are two layers. Gemini gives an optional, labelled second opinion grounded in Google Search, but it never blocks or flags anything. The official check is a fair-price table: a need's price 20% or more above it gets a yellow flag, and so does a bill 20% above market. Today that table is a labelled sample snapshot. It can be refreshed from government price data with `scripts/refresh_prices.py`.

**Privacy and law**

15. *Personal data?* Public pages mask names and phones and round GPS to about 1 km. Photos shown to the public have their EXIF data (including GPS) stripped, and the originals are visible only to staff. This follows DPDP Act 2023 principles (data minimisation, purpose limitation).
16. *80G?* Donors who save their PAN get an 80G receipt, and the admin downloads the yearly donor statement as a CSV in the Form 10BD layout. Under the Income-tax Act 2025 (from 1 Apr 2026), this is section 354 and Form No. 113. The NGO's numbers in the demo are samples.

**Scale, cost and reality**

17. *What does it cost to run?* ₹0 on free tiers: Render, Atlas M0 and GitHub. A real NGO would pay only for SMS and the payment gateway's normal fees.
18. *Will it scale?* The app is stateless, so you add more servers behind a load balancer. MongoDB has indexes on the case codes. The ledger is append-only, and verification is linear but quick at NGO scale (thousands of entries). It could check only from the last anchor.
19. *Why should an NGO adopt this? It's more work.* It is built to be *less* work: one Today inbox, pre-filled purchase forms, "Close all clean" in one click, and voice entry for field staff. In return, the NGO gets a public Trust Score that brings in donors.
20. *What would you build next?* Real Razorpay and SMS (configuration only), a live government price feed, an offline phone app for coordinators in low-signal villages, and an open data API so journalists and auditors can verify independently.
21. *Why does the Trust Score matter?* It combines 4 things: spending proven on time, speed from approval to close, open red flags, and public questions answered within 7 days. Donors can compare NGOs, and the page tells the NGO exactly how to raise its score, so it pushes NGOs to work harder.
22. *What happens to leftover money?* If the bill comes in under plan, the leftover moves to the General Fund at close. That move is on the ledger, and the donor is told. Nothing just vanishes.

## 6. If something breaks live
- Say "This is exactly what the tamper check is for" if the ledger goes red unexpectedly, then press Undo in the Tamper demo.
- If the online site is slow, Render may be waking up (wait 30–50 s). Keep the backup video ready (`05_DEMO_SCRIPT.md`, last line).
