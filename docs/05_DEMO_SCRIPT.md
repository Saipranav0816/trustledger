# 05 — DEMO SCRIPT (5 minutes, uses the built-in demo data)

Start: `uvicorn app.main:app` (fresh start = fresh demo data). TL-0005 (the need delivered live) is placed at the venue (`DEMO_SITE_LAT/LNG`, default RNSIT Bengaluru); if presenting elsewhere, set those in `.env` before starting, or the live photo is flagged as far away. Open two browser windows: one logged in as admin, one private window for the donor/public. Have a phone ready to scan a QR. For the Live Wall, start the server with `uvicorn app.main:app --host 0.0.0.0` and open the wall on the projector using the laptop's Wi-Fi address (e.g. `http://192.168.1.20:8000/wall`), so judges' phones on the same Wi-Fi can open the QR. Use Chrome for the voice demo.

| Time | Who | Click | Say |
| --- | --- | --- | --- |
| 0:00 | — | Home page | "Once money reaches an NGO, its trail is lost. TrustLedger makes the software enforce accountability in 5 steps." Point at the 5 boxes, the totals and the Trust Score. |
| 0:30 | Coordinator `coord@demo.org` | Post a need → 🎤 (English or Kannada) → say: "name Anil Kumar, phone 90000 12345, village Uttarahalli, 25 kg rice and 2 blankets" → the form fills → point at the fair-price box → add a title if empty → "Use my location" → Post | Step 1: "A field worker just says the need, in their own language. The app fills the form and checks prices against the market." (No mic or no Chrome: type the same sentence in the box and press "Fill the form". Don't reuse a seeded phone like 9876543221 or 9900112233: that is flagged as a duplicate, which is the TL-0008 story.) |
| 1:00 | Admin `admin@demo.org` | Today → the new need is green → Approve | Step 2. Point at TL-0008 in red: "Same beneficiary phone as a need we already funded, caught automatically." |
| 1:30 | Judges + projector | Projector shows `/wall`. Invite a judge to scan the QR, type their first name, press Give ₹100 → Success | Step 3: "Your ₹100 is locked to one need." Their name, a pin on the village and the new ledger hash pop up on the wall in about 2 seconds. |
| 1:50 | Judge's phone | On the receipt they just got: QR / "Watch my rupee travel" | "Follow it on a map: you, the NGO, the shop, the village. Every stop has its proof and its hash." (Use a closed need's receipt, e.g. from `donor@demo.org` → My donations → TL-0001, to show all four stops.) |
| 2:15 | Admin | Today → TL-0005 is bought; Coordinator → Collect proof on TL-0005 → photo → Send code → SMS inbox → enter code | Step 4: "The family, not the volunteer, confirms with a code on their phone. No phone? A village witness, or a paper slip that an admin must check." |
| 3:00 | Admin | Today → TL-0004 red: "photo 17.8 km from the village" → try Verify & close → blocked. TL-0003 green → Verify & close | Step 5: "Fraud is blocked by the system, clean cases close in one click." |
| 3:40 | Admin | Tamper demo → "Inflate a donation" → ledger turns red at the exact entry → Undo → green | "A dishonest insider edits the database directly. The chain breaks at that entry. Like a blockchain, without a blockchain." |
| 4:20 | Public | Dashboard, Trust score, a case page with masked beneficiary | "Anyone can audit. Personal data is masked under the DPDP Act." |
| 4:35 | Donor | Receipt → "80G tax receipt"; admin → Tax (80G) → Download CSV | "Donors get their 80G receipt; the NGO gets the yearly statement for the tax portal in one click." (Optional if time is short.) |
| 4:45 | — | — | "Free, open-source stack any grassroots NGO can run. SDG 16: accountable, transparent institutions." |

Backup: if anything fails live, restart the server (demo data reloads) or play the recorded video.
