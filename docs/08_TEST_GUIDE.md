# How to check TrustLedger yourself

> Repo copy of the project file `testing/HOW_TO_TEST.md` (kept identical). Automated tests: `python -m pytest -q`. Manual cases below, Stage 1 to Stage 18.

> **Internal tests done 9 Dec, ~9:45 PM IST:** 108/108 automated and 63/63 end-to-end pass (report: docs/09_INTERNAL_TEST_REPORT.md). The "not tested yet" labels below mean "not yet walked by a person in a browser".

## 🎨 Open the new look (Windows, step by step)

Open **PowerShell** and paste these lines one at a time.

If you already have the `trustledger` folder from before:

```
cd trustledger
git fetch origin
git checkout claude/project-thread-m75ra5
git pull
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app
```

If you don't have the folder yet:

```
git clone https://github.com/Saipranav0816/trustledger
cd trustledger
git checkout claude/project-thread-m75ra5
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app
```

When it asks "Overwrite .env?", type **Yes**.

Then open **http://localhost:8000** in Chrome. If the page still looks black and white, press **Ctrl + F5** once to reload the new styles.

Logins (password **demo1234** for all). On the login page you can just tap a demo-account button:
- Admin: admin@demo.org (a second admin: admin2@demo.org)
- Field coordinator: coord@demo.org
- Donor: donor@demo.org

To see the phone layout on the laptop, press **F12**, then **Ctrl + Shift + M**, and pick a phone such as "iPhone 12 Pro". To open it on your real phone (same Wi-Fi), start the app with `uvicorn app.main:app --host 0.0.0.0` and open `http://<your laptop's IP>:8000` (find the IP with `ipconfig`).

Stop the app with **Ctrl + C**.

---

## ⭐ Demo-day quick start (read this first)

1. Get the latest version and reset your settings file (this replaces your old `.env`, which is missing new lines):

```
cd trustledger
git pull
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app
```

(Mac: `source .venv/bin/activate` and `cp .env.example .env`.) When it asks "Overwrite .env?", type **Yes**.

2. Open http://localhost:8000. The app now starts **already filled with demo data**: 6 needs, only the ones the demo uses (TL-0001 closed, TL-0002 ready to close, TL-0003 planted far-photo fraud, TL-0004 bought and waiting for live delivery, TL-0005 half funded, TL-0006 planted duplicate beneficiary), extra donors arjun@demo.org and meera@demo.org (password demo1234).
3. Follow `docs/05_DEMO_SCRIPT.md` in the repo: a 5-minute click-by-click script.
4. Admin → **Tamper demo** page: "Inflate a donation" turns the ledger red, "Undo" turns it green.
5. Restarting the app resets everything to the fresh demo data. Use that as your reset button between rehearsals.
6. Styling works without internet now. Only the map background needs Wi-Fi.

When posting a need live, use a beneficiary mobile that isn't in the demo data (the script suggests Anil Kumar, 9000012345, Uttarahalli), otherwise it's correctly marked as a duplicate.

---


This guide grows as each stage lands. Each stage has a short list of things to click and what you should see.

## One-time setup on your computer

You need Python 3.10 or newer (https://www.python.org/downloads/, tick "Add Python to PATH" on Windows) and Git (https://git-scm.com/downloads).

Open a terminal (Windows: Command Prompt or PowerShell) and paste these lines one at a time:

```
git clone -b claude/project-thread-m75ra5 https://github.com/Saipranav0816/trustledger
cd trustledger
python -m venv .venv
```

Then switch the terminal into that environment. Copy only the line for your computer.

Windows (PowerShell or Command Prompt):

```
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Mac or Linux:

```
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Tip: paste one line at a time and press Enter after each.

## Every time you want to run it

Windows:

```
cd trustledger
git pull
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Mac or Linux: same, but use `source .venv/bin/activate` instead of the third line.

(`git pull` gets the newest stage. `pip install` only matters if a stage added packages, but it is safe to run every time.)

Open http://localhost:8000 in your browser. Press Ctrl+C in the terminal to stop it.

The app keeps data in memory for now, so everything resets when you stop it. That is expected.

To run the automatic tests (open a second terminal, activate the same way):

```
python -m pytest -q
```

You should see "passed" and no "failed".

## Demo logins (password for all: demo1234)

| Email | Role |
|---|---|
| donor@demo.org | Donor |
| coord@demo.org | Field coordinator |
| admin@demo.org | Admin |
| admin2@demo.org | Second admin |

Tip: use "Log out" (top right) before switching to another account, or use a private/incognito window per role.

## Stage 1: login and roles

| # | Do this | You should see |
|---|---|---|
| 1 | Open http://localhost:8000 | Home page with the 5 steps: Need, Approve, Donate, Deliver, Close |
| 2 | Without logging in, open http://localhost:8000/admin | You are sent to the Log in page |
| 3 | Log in as donor@demo.org with a wrong password | Red text "Wrong email or password." |
| 4 | Log in as donor@demo.org / demo1234 | "Approved needs" page, your name and a DONOR tag top right |
| 5 | While logged in as donor, open http://localhost:8000/admin | A big "403 Your role cannot open this page." |
| 6 | Log out, log in as coord@demo.org | "Coordinator desk", COORDINATOR tag |
| 7 | Log out, log in as admin@demo.org | "Admin desk", ADMIN tag |
| 8 | Log out, click "Donate as new donor", sign up with any email | You are logged in as a new DONOR |
| 9 | Sign up again with the same email | "An account with this email already exists" |

Expected for now (not bugs): the pages say "filled in by the next build stage", and "Verify the ledger" and "Post a need" show a not-found page. Those come in later stages.

## Stage 2: post a need, approve it, public ledger

Run `git pull` first, then start the app again.

| # | Do this | You should see |
|---|---|---|
| 1 | Log in as coord@demo.org. Fill "Post a need": a title, beneficiary name, a 10-digit mobile, village, at least one item with qty and cost, latitude/longitude (or click "Use my location"). Click "Post need for approval" | "Need TL-0001 posted. It now waits for admin approval." and it shows under My needs as PENDING APPROVAL |
| 2 | Log out. Open http://localhost:8000/case/TL-0001 | Not found. Unapproved needs are hidden from the public |
| 3 | Log in as admin@demo.org. On the Admin desk, type a cap much higher than the estimate and click Approve | Red message: cap cannot exceed the estimate by more than 10% |
| 4 | Type the estimate (or up to 10% more) and click Approve | "Approved TL-0001 with a cap of ₹..." |
| 5 | Log out. Click "Needs" | The need is listed with the beneficiary shown as R*** K*** |
| 6 | Click the need | Case page with name and phone masked, item table, and 2 ledger entries |
| 7 | Click "Ledger", then "Verify ledger" | Green "verified" result |
| 8 | Log in as admin@demo.org, post a need yourself from "Post a need", then try to approve it on the Admin desk | Red message: you cannot approve a need you posted yourself |
| 9 | Log out, log in as admin2@demo.org and approve that need | It is approved. This is "separation of duties" |
| 10 | Post another need as coordinator, then reject it as admin with a reason | "Rejected TL-000x", and it never appears on the public Needs page |
| 11 | Try posting a need with a mobile like "12" | Red message: phone must be a 10-digit mobile number |

The tamper demo (ledger turning red) needs a real database you can edit by hand, so it can't be done with the default in-memory setup. The screenshot sheet shows what it looks like.

## Stage 3: donate (demo payment, no Razorpay account needed)

You don't need any keys. With the Razorpay lines in `.env` left empty, the app uses its built-in **demo payment gateway**. It is clearly labelled "no real money", and the payment is checked the same way a Razorpay payment would be.

| # | Do this | You should see |
|---|---|---|
| 1 | Post a need as coord@demo.org and approve it as admin@demo.org (Stage 2 steps) | Need is open for donations |
| 2 | While logged in as an admin, open the need | "Staff accounts cannot donate". No Pay button |
| 3 | Log out, open the need, click "Log in to donate", log in as donor@demo.org | You come back to the same need, with a box saying "DEMO PAYMENT MODE · no real money" |
| 4 | Type more than "Still needed" and click "Pay with demo gateway" | Red "Only ₹... is still needed" |
| 5 | Type 500, click "Pay with demo gateway", then press **Failure** | "Demo payment failed. No donation was recorded." Nothing is added |
| 6 | Try again with 500 and press **Success** | A receipt page with ₹500, a Contribution ID (CN-...), marked DEMO PAYMENT |
| 7 | Click "My donations" | Your donation listed as PAID with Receipt and "Follow my rupee" links, and the failed one as FAILED |
| 8 | Go back to the need | The progress bar moved |
| 9 | Ledger → Verify ledger | Green, with a donation.paid entry |
| 10 | Donate the rest ("All ₹...") | The need shows "Fully funded. Thank you!" with no Pay button |

If you get Razorpay test keys later, put them in `.env` and restart. The real Razorpay popup is then used automatically, and you test it with card 4384 7968 2770 3274, any future date, any CVV.

## Stage 4: buy items with donated money (invoice + stock)

Have a photo or PDF of any bill ready (a phone photo of a shop receipt is fine).

| # | Do this | You should see |
|---|---|---|
| 1 | Fully fund a need (Stage 3), then open it | "Fully funded. Thank you!" and no Pay button |
| 2 | Log in as admin@demo.org, open Admin | Section "Step 4 · Buy items with donated money" listing the funded need with Raised / Spent / Unspent |
| 3 | Click "Record purchase" and enter an amount larger than Unspent, with vendor, invoice no and file | Red "Overspend blocked: only ₹... is unspent" |
| 4 | Try uploading a file that is not JPG/PNG/WEBP/PDF | Red "Upload a JPG, PNG, WEBP or PDF file" |
| 5 | Enter a correct amount and file, keep the "dispatch now" tick, Save | "Purchase recorded"; the need shows ALLOCATED and Spent goes up |
| 6 | Back on the purchase page, click the file hash link under "Purchases so far" | Your invoice file opens |
| 7 | Click "Stock" in the top menu | Each item has a batch ID (B-...), with In, Out and Balance |
| 8 | Record a purchase for another need with the tick OFF, then on Stock type more than the Balance and click Out | Red "Negative stock blocked" |
| 9 | Type 1 and click Out | "1 dispatched", Balance goes down by 1 |
| 10 | Try "Record purchase" on a need that has no donations yet | Refused: purchases only after donations arrive |
| 11 | Ledger → Verify ledger | Green |

## Stage 5: deliver with proof, verify and close, "Follow my rupee"

This completes the 5-step story. Use a phone photo that has location saved (phone camera with location on), or allow location when the browser asks.

| # | Do this | You should see |
|---|---|---|
| 1 | Do Stages 2 to 4 for one need (post, approve, donate, record purchase) | Need is ALLOCATED |
| 2 | Log in as coord@demo.org. On the Coordinator desk, find "Step 4 · Deliver" and open the need | Three boxes: 1 Vendor invoice (green tick), 2 Delivery photo with GPS, 3 Beneficiary OTP |
| 3 | Upload a photo with no location and block location in the browser | Refused: no location found |
| 4 | Upload a photo with location (or allow browser location) | "Delivery photo saved", box 2 turns green |
| 5 | Click "Send code to beneficiary", type a wrong code, Confirm | "Wrong code" |
| 6 | Click "SMS inbox (simulated)" at the top, copy the 6-digit code, go back and Confirm it | "Beneficiary confirmed delivery", case becomes PROOF SUBMITTED |
| 7 | Log in as admin2@demo.org (not the admin who posted). Admin → "Step 5" → open the need | Invoice, photo and OTP shown, with "Verify & close" and "Send back" |
| 8 | Click "Verify & close" | Case becomes VERIFIED & CLOSED |
| 9 | Log in as donor@demo.org → My donations → "Follow my rupee" | A timeline of every step from need to closure, each with its ledger hash, and a green "Ledger verified" badge |
| 10 | Open the "Follow my rupee" link in a private window | It works for anyone, with the beneficiary still masked |
| 11 | Optional: 5 wrong codes in a row | "Too many wrong tries". Send a new code to continue |
| 12 | Optional: as admin, "Send back" with a reason | The coordinator must upload a new photo and get a new code |

### 2-minute demo script for judges

1. Home page: "every rupee locked to a real need".
2. Coordinator posts a need → admin approves with a cap.
3. Donor pays through the demo gateway (say: "the real Razorpay popup plugs in here with test keys") → receipt with Contribution ID.
4. Admin records the purchase with the invoice photo → overspending is blocked.
5. Coordinator uploads the delivery photo → beneficiary OTP → admin verifies and closes.
6. Donor opens "Follow my rupee": every step, every hash, green verified badge.
7. Ledger page → Verify: green. (If you run with a real MongoDB, edit one number and show it turn red.)

## Stage 5b: proof without a phone, admin "Today" inbox, spot checks, auto-approve

Tip: give each need a **different beneficiary mobile number**. If two needs share a number, the app marks the second one amber ("same phone as TL-xxxx"). That's a fraud check, not a bug.

| # | Do this | You should see |
|---|---|---|
| 1 | As admin, click **Witnesses** and add one: name, 10-digit mobile, role, and a village spelled exactly like the need's village | The witness appears in the list |
| 2 | Take a need through to delivery (Stages 2 to 4). As coordinator, open Deliver and upload the photo | Three ways to confirm: A beneficiary phone, B village witness, C paper slip |
| 3 | Under B, pick the witness and click Send, then copy the code from SMS inbox and Confirm | The code went to the witness, and delivery is confirmed |
| 4 | On another need, open "C · paper slip", upload a photo of a slip, and save | "A yellow LOW_PROOF flag was raised" |
| 5 | As admin, click **Today** | One list: red problems at the top, then amber/yellow, then green. Each row has coloured checks (invoice, photo distance, confirmation method, flags) |
| 6 | On a green "Check proof and close" row, click **Verify & close**, or click **Close all clean (N)** at the top | Only the all-green cases close. Witness, paper-slip and far-photo cases stay open for you to look at |
| 7 | Open the paper-slip case and try to close it | Blocked by the open flag. Resolve it with a note of 10+ characters, then close |
| 8 | Post two needs as coordinator, tick them in Today, and click "Approve ticked needs" | Both approved. A need you posted yourself is never approved by you |

**Optional (needs a setting in `.env`):**
- Add `AUTO_APPROVE_MAX=5000` and restart. A need under ₹5,000 is approved by "system:auto-approve", and Today shows **Undo auto-approval** for 24 hours.
- Add `SPOT_CHECK_RATE=1` and restart. After you close a need, Today asks for a **spot check**: write who you called or visited (10+ characters), then click All good or Problem.

## Stage 6: red flags, QR receipt, public dashboard, donor alerts

First make sure your `.env` has this line (older copies don't), then restart:

```
FEATURES=redflags,qr,dashboard,notify
```

**Red flags.** Each of these should show up on **Red flags** (admin menu) and turn the need red in Today:

| Try this | Flag you should see |
|---|---|
| Post a need with a beneficiary mobile you already used | DUPLICATE_BENEFICIARY (same phone) |
| Same village, almost the same name (e.g. "Ramesh Kumar" / "Ramesh Kumaar") | DUPLICATE_BENEFICIARY (similar name) |
| Record a purchase reusing an invoice number or the same invoice photo from another need | INVOICE_REUSED |
| Approve a cap above the estimate, then record an invoice more than 5% over the estimate | INVOICE_OVER_ESTIMATE |
| Upload the same delivery photo on two needs (or again after "Send back") | PHOTO_REUSED |
| Upload a delivery photo taken far (5 km+) from the need's location | PHOTO_FAR_FROM_SITE |
| Upload a delivery photo taken before the need was posted | PHOTO_TOO_OLD |

A flagged need cannot be closed until an admin resolves each flag with a written note.

Tip: during a normal demo, use a **different invoice photo and delivery photo for each need**, otherwise the reuse flags will (correctly) fire.

**Other add-ons:**
| Do this | You should see |
|---|---|
| Open a receipt | A QR code. Scan it with your phone camera (while the phone is on the same Wi-Fi it needs the PC's IP instead of localhost) and it opens "Follow my rupee" |
| Log out, click **Dashboard** | Totals, a green "Ledger intact" badge and a map of needs (map needs internet) |
| Log in as donor, look top right | A 🔔 with a number. Click it to see alerts: Donated, Bought, Delivered, Closed |

**Nightly anchor (optional, for the technical judge):** `python -m scripts.anchor` writes `anchors/<date>.json`; `python -m scripts.anchor --check` re-checks it.

## Stage 7: My Impact, public concerns, Trust Score, signatures, thank-you, admin 2FA

Update the FEATURES line in your `.env` to:

```
FEATURES=redflags,qr,dashboard,notify,myimpact,concerns,trust,signatures,thanks
```

| # | Do this | You should see |
|---|---|---|
| 1 | Home page | A Trust Score out of 100 |
| 2 | Take a need through delivery with the **phone code** (A) or **witness** (B) | After confirming, a "thank-you" box on the Deliver page |
| 3 | Type the family's message and save **without** the consent tick | Refused: the family must agree first |
| 4 | Tick consent and save, then close the need as admin2 | The message shows on the public need page and on "Follow my rupee", and the donor's 🔔 gets it |
| 5 | Log in as donor → **My impact** | Totals, milestones and a share card with a QR. "Download card" saves a picture |
| 6 | Log out, open any need, click "⚑ Raise a concern", write 10+ characters | The concern appears publicly on the need |
| 7 | Log in as admin → Today | A banner about the open concern. Answer it under Concerns. The answer shows publicly |
| 8 | Click **Trust score** | The score with its 4 parts and what each is based on |
| 9 | Open http://localhost:8000/signatures | Every staff action signed, "N valid signature(s)" |

**Optional, admin 2FA:** add `,twofa` to the end of the FEATURES line and restart. Logging in as admin then shows a QR: scan it with Google Authenticator (or any authenticator app), enter the 6-digit code and you're in. Next time it asks for the code. Donors are not affected. Leave this **off** for the demo unless you've set up the app on your phone.

## Stage 10: the team's 7 ideas (built 9 Dec, not tested yet)

Nothing in this stage has been run yet. The team decided to test everything after the whole build is complete. First, get the new code and reset your settings file, because the FEATURES line and the new NGO/Live Wall lines changed:

```
git pull
copy .env.example .env
uvicorn app.main:app --host 0.0.0.0
```

(Mac: `cp .env.example .env`.) Then run the automated tests once. They include 7 new test files for this stage:

```
python -m pytest -q
```

Use **Chrome or Edge** for the voice test.

**A. Voice need entry** (log in as coord@demo.org → Post a need)
| # | Do this | You should see |
|---|---|---|
| A1 | Look at the top of the form | A "🎤 Say the need" box with English / ಕನ್ನಡ / हिन्दी and a mic button |
| A2 | Choose English, press 🎤, allow the microphone, say "name Anil Kumar, phone 90000 12345, village Uttarahalli, 25 kg rice and 2 blankets", press Stop | The words appear in the box, then name, phone, village and two item rows fill in. The message says how many items were filled |
| A3 | Choose ಕನ್ನಡ and say "ಹೆಸರು ಲಕ್ಷ್ಮಿ, ಹೊಸಹಳ್ಳಿ ಗ್ರಾಮ, 10 ಕೆಜಿ ಅಕ್ಕಿ ಮತ್ತು ಎರಡು ಲೀಟರ್ ಎಣ್ಣೆ" (start from an empty form) | Village and the rice and oil rows fill in. Phone is listed as "Not heard" |
| A4 | Choose हिन्दी and say "नाम सीता, गांव रामपुर, 20 किलो चावल और 3 किलो दाल" | Rice 20 and dal 3 filled |
| A5 | No mic: type "2 blankets at 350 rupees" in the box and press "Fill the form" | One row: Blanket, 2, ₹350 each |
| A6 | Open the page in Firefox | The mic button says "Voice needs Chrome or Edge", and typing still works |
| A7 | Change something the voice filled, then Post | The need is saved with what you see in the form, nothing more |
| A8 | Remove `voice` from FEATURES and restart | The mic box is gone and the form still works |

**B. Addable village items** (Items in the top bar)
| # | Do this | You should see |
|---|---|---|
| B1 | As coordinator, open **Items** | 16 starter items with unit and reference price |
| B2 | Propose "Mosquito net", unit piece, ₹250, other words "net" | "Sent to an admin for a one-time approval"; it is listed under "Waiting for an admin" |
| B3 | Propose "mosquito NET" again | Refused: already on the list or waiting |
| B4 | Log in as admin@demo.org → Today | An amber task "New village item to approve" with "Add to item list" and "Not needed" |
| B5 | As admin, propose an item yourself, then look at Today | Your own item says "another admin approves". Pressing approve is refused. admin2 can approve it |
| B6 | Approve the mosquito net, then as coordinator open Post a need and start typing "Mos" in an item box | "Mosquito net" is suggested. Picking it fills ₹250 in "₹ each" |
| B7 | Admin → Ledger | `catalog.proposed` and `catalog.approved` entries |

**C. Fair-price check** (Post a need)
| # | Do this | You should see |
|---|---|---|
| C1 | Add item "Rice (kg)", qty 25, ₹ each 48 | Box under the items: Rice fair ₹45 each, you entered ₹48 (+7%), "within fair range" |
| C2 | Change ₹ each to 60 | Red "+33%" and "⚠ … above market: an admin will be asked to check" |
| C3 | Item "Rice 25 kg bag", qty 1, ₹1375 | Fair ₹1,125 each (+22%) |
| C4 | Item "Wheelchair" | "no market price (not checked)" |
| C5 | Post the need with rice at ₹60 (fresh phone number), then admin → Today | That need shows a yellow flag ABOVE_FAIR_PRICE with the numbers. It must be resolved with a note before closing |
| C6 | Fund a need whose items are all food, then record a purchase whose bill is 20%+ above market | Yellow flag BILL_ABOVE_MARKET |
| C7 | Open http://localhost:8000/fairprice/prices | The price list, with its source and "as_of" date (sample) |

**D. Live Wall** (needs the phone and laptop on the same Wi-Fi)
| # | Do this | You should see |
|---|---|---|
| D1 | Find your laptop's Wi-Fi IP (`ipconfig`, e.g. 192.168.1.20). On the laptop open http://192.168.1.20:8000/wall | Full-screen page: big QR, "Now funding" with a bar, map, 24 h totals, latest gifts with ledger hashes |
| D2 | Scan the QR with your phone | "Give ₹100 to …" page on the phone |
| D3 | Type a first name, keep "Show my first name" ticked, press Give → Success | Within ~2 s the wall shows your name and ₹100 (black flash), a ring on the village pin, and the new ledger # and hash. The counters go up |
| D4 | Do it again with the tick removed | The wall shows "A kind guest" |
| D5 | Press Give with an empty name | "Please type your first name" |
| D6 | Admin → Ledger → Verify | Still green; the wall gifts are normal `donation.paid` entries |
| D7 | Keep giving until the need is nearly full | The wall moves on to another open need. When none is left, the phone says "All needs are funded" |

**E. Rupee tracker**
| # | Do this | You should see |
|---|---|---|
| E1 | As donor@demo.org → My donations → open the TL-0001 receipt → "Watch my rupee travel on a map" | Map with 4 stops: You → NGO → Vendor (approximate) → Hosahalli. A ₹ coin moves through them. Each stop shows its proof and ledger hash |
| E2 | Press Replay | The animation runs again |
| E3 | Open a receipt for a need that is only funded (e.g. TL-0005) | Vendor and village stops are grey with "not yet" |
| E4 | Scan the receipt QR with your phone | The trail page opens with the same map at the top |
| E5 | Click "see proof" on the village stop | The delivery photo (without GPS data) |

**F. WhatsApp share**
| # | Do this | You should see |
|---|---|---|
| F1 | Open an open need (e.g. TL-0005) | "Ask friends on WhatsApp". It opens WhatsApp with "… still needs ₹…" and the link |
| F2 | Open a closed need (TL-0001) | "Share the delivery proof" |
| F3 | Open a receipt and a trail page | "Share that I gave" / "Share this trail" |
| F4 | Read the message text | No beneficiary phone number. The name is not in the message |

**G. 80G receipts and the yearly statement**
| # | Do this | You should see |
|---|---|---|
| G1 | As donor → open any receipt → "80G tax receipt" | Asked to add PAN and address first |
| G2 | Enter PAN "ABC" | "PAN must look like ABCDE1234F" |
| G3 | Enter ABCDE1234F and an address | The receipt: NGO name, PAN, 80G number, receipt no 80G/2026-27/CN-…, amount in words, and a black "SAMPLE ONLY · NOT VALID FOR TAX · DEMO PAYMENT" bar. Print works |
| G4 | My donations | A box saying your PAN is saved (masked) |
| G5 | Log out and open the /tax/receipt/… link | Login needed. Another donor gets "not found" |
| G6 | Public receipt page | Never shows the PAN |
| G7 | Admin → **Tax (80G)** | Year 2026-27, one row per donor, warnings for donors without PAN, demo payments and the sample 80G number |
| G8 | Download CSV and open it in Excel | 12 columns, from "Sr. No." to "Amount of donation (Indian rupees)". A `tax.statement_exported` ledger entry |

**H. Switching off** — remove all 7 names (`voice,catalog,fairprice,livewall,tracker,whatsapp,tax80g`) from FEATURES and restart: the 5-step flow, Today, trail and receipts still work, and the new buttons and pages are gone.


## Stage 11: new look and road-following rupee tracker (built 9 Dec, not tested yet)

**A. New look** (laptop and phone)
| # | Do this | You should see |
|---|---|---|
| A1 | Open the home page | Cream background, a big welcome line, orange "Find a need to support" button, the 5 steps as cards, live numbers, Trust Score and 3 needs |
| A2 | Make the window narrow (or use phone mode, F12 → Ctrl+Shift+M) | A bottom tab bar (Home, Needs, Dashboard, Ledger, Log in). Buttons become full width |
| A3 | Log in with the "Donor" demo button | The form fills in by itself; after login the tabs change to Home, Needs, My gifts, Impact, More |
| A4 | Open a need (TL-0005) | "Where it stands" banner, who it helps, what the money buys, and a give box on the right (on a phone the give box comes first) |
| A5 | Give ₹500 → pay | New payment screen with a green "Pay" button and a DEMO badge, then a "Thank you, Divya!" receipt |
| A6 | Log in as admin → Today | "Good morning, Asha", colour chips explaining the lights, each task as a card with a coloured left edge |
| A7 | On the phone, tap **More** | A sheet slides up with every other page and Log out |
| A8 | Coordinator → Post a need on a phone | Item rows as small boxes (item on top, qty and price below), and a "Ready to deliver" card at the top if anything is waiting |
| A9 | Any table on a phone (Ledger, My donations) | Rows become cards with small labels |
| A10 | Open /wall | Dark projector page with saffron accents |
| A11 | Press a button that saves something | It briefly says "Working…" so it can't be pressed twice |

**B. Rupee tracker follows roads** (needs internet the first time)
| # | Do this | You should see |
|---|---|---|
| B1 | Start the app with internet, wait 30 seconds, then open a closed need's receipt (TL-0001) → "Watch my rupee travel on a map" | The ₹ coin goes from You to the NGO along a dotted curve (the online payment), then **along real roads** to the shop and then to the village |
| B2 | Press Replay | It runs again |
| B3 | Turn the internet off and restart the app, then open the same map | Still road-shaped: routes are saved after the first time |
| B4 | Put `ROUTING=off` in `.env` and restart | Straight dashed lines instead (fallback) |
| B5 | Optional, for an offline venue: with internet, run `python -m scripts.fetch_routes` | It prints how many routes it saved into the app |

## Stage 12: online on Render + Atlas (built 9 Dec, not tested yet)

Setup steps: `docs/07_DEPLOY_GUIDE.md`. Use your `https://….onrender.com` address in place of SITE.

- **C1 Health:** open SITE/health. Expected: `{"ok":true}`.
- **C2 Demo data once:** the home page shows the sample needs. Push any change, wait for "live" in Render, and reload. Expected: the same needs, no duplicates, nothing wiped.
- **C3 Photos survive a restart:** as coordinator, upload a delivery photo on a need. In Render, go to Manual Deploy → Restart service (or push), then open the same need again. Expected: the photo still shows. In Atlas → Browse Collections, `file_blobs` has entries.
- **C4 Private originals:** log out and open the photo link of an original (not `pub_`). Expected: Not found. The public copy still opens.
- **C5 Three laptops:** donor, coordinator and admin log in at the same time. A donation on laptop 1 shows in the admin Today list on laptop 3 after a refresh.
- **C6 Live Wall over mobile data:** on a phone with Wi-Fi off, scan the `/wall` QR. Expected: the give page opens on onrender.com, and after Success the name appears on the wall within about 2 seconds.
- **C7 Tracker roads:** open `/track/TL-0001` twice. Expected: road-shaped lines, and the second load is instant.
- **C8 Sleep and wake:** after 15 minutes with no visits (and UptimeRobot off), the first visit takes up to about 1 minute, then pages are fast.
- **C9 Photo reuse flag online:** upload the same delivery photo on two different needs. Expected: a yellow photo-reuse flag on the second need (this reads the photo back from Atlas).
- **C10 Ledger:** the footer link "Verify the ledger" shows green on the online copy.

## Stage 13: General Fund, "give where it's needed most" (built 9 Dec, not tested yet)

The sample ₹3,000 fund gift from Arjun only appears on a fresh database. On Render with old data, first drop the `trustledger` database in Atlas and restart the service.

- **G1 Give to the fund:** as `donor@demo.org`, go to Home → "💛 Give where it's needed most" (or the Needs page button), enter ₹500, and pay with Success. Expected: the receipt says "Given to General Fund" and "Where your gift went: Not shared yet", and My donations shows "General Fund · ₹0 shared".
- **G2 Today task:** as `admin@demo.org`, open Today. Expected: an amber "Share the General Fund" task with the amount waiting.
- **G3 Suggestions:** go to Share it out (`/admin/fund`). Expected: open needs with tags such as "Closest to fully funded", "Waiting longest" and "No donations yet", plus the gifts table.
- **G4 Share:** press "Lock to TL-…" on a need, keeping the amount shown. Expected: a green message "₹… locked to TL-… from N donor gift(s)", the need's raised amount goes up, and the waiting amount goes down.
- **G5 Donor follows it:** as the donor, check the 🔔 bell ("The NGO locked ₹… of your General Fund gift…"). On the fund receipt, the share is listed. Click the share's ID: the trail says "Shared from the donor's General Fund gift by the NGO", and "Watch my rupee travel" works.
- **G6 Limits:** try to lock more than the need still needs, then more than the fund holds. Expected: a red message each time, and nothing changes.
- **G7 Own need:** as admin, post a need yourself, and have `admin2@demo.org` approve it. Back as admin, the fund page shows "You posted this need: another admin must share to it". Expected: no Lock button.
- **G8 Ledger:** footer → Verify the ledger is green. Tamper check (optional, in Atlas): change a fund gift's `allocated` value, then Verify shows red with "General Fund gift CN-…". Change it back afterwards.
- **G9 Idle money:** set `FUND_IDLE_DAYS=0` in Render's Environment (or `.env`) and restart. Expected: the Today task turns red, "waiting too long". Set it back to 3.
- **G10 Dashboard and wall:** the Dashboard shows "General Fund: given / shared / waiting". The Live Wall shows the fund gift as "General Fund", and the share does not appear twice.
- **G11 80G:** the 80G receipt link on a share opens the fund gift's receipt. The yearly CSV lists fund gifts as "Others" and does not count shares twice.

## Stage 14: livelier look (built 9 Dec, not tested yet)

- **L1 Home:** the hero shows the village picture. The ₹ coin travels from the phone, past the shop, to the house; the sun turns, trees sway and hearts rise.
- **L2 Scroll:** cards and steps slide in as you scroll. The "Live numbers" count up, and progress bars fill in.
- **L3 Buttons:** hovering a button on a laptop shows a light shine. Tapping a button on a phone shows a ripple.
- **L4 Page headers:** every page header is a warm band with a slowly turning kolam in the corner. Section titles have a small rangoli dot.
- **L5 Pictures:** the login and Give pages show the hands-with-₹-heart picture. An empty Needs list shows a basket.
- **L6 Phone:** open the site on a phone. It should scroll smoothly, with no sideways scrolling.
- **L7 Reduce motion:** turn on Windows Settings → Accessibility → Visual effects → Animation effects **Off**, then reload. Nothing moves, and everything is still visible.

## Stage 15: money saved (built 9 Dec, not tested yet)

- **S1:** open need TL-0001 on a fresh database. Expected: a green "Money saved by smart buying" panel that says "₹300 saved (12% under plan)" and "Planned ₹2,500 · bills came to ₹2,200".
- **S2:** the home page shows a "Saved by smart buying" total of ₹750 (TL-0001 + TL-0002).
- **S3:** a donor's receipt and their "Follow my rupee" trail for TL-0001 show the same panel.
- **S4:** record a bill for exactly the estimate on another need. Expected: no savings panel on that need.
- **S5 Leftover to the General Fund:** on a fresh database, TL-0001's panel says "The leftover ₹300 moved to the General Fund", and admin → General Fund shows ₹3,300 waiting, including a gift "Leftover from TL-0001". Record a bill below plan on another need, deliver it, and close it. Expected: its leftover appears in the General Fund, its donors get a 🔔 "closed ₹… under budget" alert, and Verify the ledger stays green.

## Stage 16: plain-language ledger and the 6 demo needs (built 9 Dec night, internal tests pass)

**Online:** first drop the `trustledger` database in Atlas, then restart the service in Render, so the new demo data loads.

- **P1:** the home page and the Needs page show only the demo needs: TL-0004 (medicines), TL-0005 (solar lamps), and TL-0001 under "closed".
- **P2:** as admin, Today shows:
  - TL-0002 green, ready to close
  - TL-0003 red, photo far away
  - TL-0004 waiting for delivery
  - TL-0006 red, duplicate phone
  - "Share the General Fund", with ₹3,300 waiting
- **P3:** open Ledger as a visitor. Expected:
  - the page is titled "The public record book"
  - each entry is a card with an icon and one plain sentence (for example "₹3,000 was given…" or "An admin checked the bill… and closed need TL-0001")
  - entries say "By An admin" or "By A field coordinator", with no emails
- **P4:** the filter chips (Money, Proof, Steps, Warnings, Questions) show only that kind of entry.
- **P5:** "Check nothing was changed" shows a green "✓ Nothing has been changed". Then, as admin, use Tamper demo → "Inflate a donation", and the Ledger shows a red "✗ Something was changed at record #…" with that card marked "changed!". Undo turns it green again.
- **P6:** "Technical details" on any card shows the stamp (hash) and the previous stamp.

## Stage 17: review fixes and realistic demo data (built 9–10 Dec night, related tests pass)

**Online:** drop the `trustledger` database in Atlas again, then restart the service in Render.

- **R1:** amounts have commas everywhere (₹12,500, not ₹12500), and nothing says "(s)".
- **R2:** as admin, open Review on TL-0003. The warning reads in words ("Photo taken far from the home"), not as a code.
- **R3:** open TL-0001 and TL-0002. The delivery photos look like a home with a person and boxes. The bills look like shop bills.
- **R4:** the Ledger dates are spread over the last 3 weeks, not all from today. "Check nothing was changed" is still green.
- **R5:** open Trust Score. It shows about 90/100, a "Why this score exists" card, and a "How the NGO raises it" column.
- **R6:** the Signatures page shows no emails. In the Ledger, a GPS point in "Technical details" has only 2 decimals.
- **R7:** the Dashboard map has a legend (green = closed, white = still open), and the popups say "Raising money" and so on.
- **R8:** the admin greeting matches the time of day.

## Stage 18: Gemini second opinion on prices (built 10 Dec, feature tests pass)

**Setup:** add `GEMINI_API_KEY` in Render → Environment, then wait for the redeploy.

- **G1:** with no key, open "Post a need" as the coordinator. There is no Gemini button, and `/aiprice/status` shows `"enabled": false`.
- **G2:** with the key set, the "✨ Ask Gemini for a second opinion" button appears under the fair-price box.
- **G3:** type "Rice (kg)", qty 25, ₹70 each, then press the button. Within a few seconds you see a price range per kg, "looks high", source links (when checked against Google Search), and "AI estimate… use it as a hint".
- **G4:** change the price to ₹48 and ask again. It shows "fair".
- **G5:** post the need. No flag comes from Gemini: only the normal fair-price flag can appear.
- **G6:** `/health` shows the live commit.
