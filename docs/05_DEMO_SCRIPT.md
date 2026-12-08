# 05 — DEMO SCRIPT (5 minutes, uses the built-in demo data)

Start: `uvicorn app.main:app` (fresh start = fresh demo data). TL-0005 (the need delivered live) is placed at the venue (`DEMO_SITE_LAT/LNG`, default RNSIT Bengaluru); if presenting elsewhere, set those in `.env` before starting, or the live photo is flagged as far away. Open two browser windows: one logged in as admin, one private window for the donor/public. Have a phone ready to scan a QR.

| Time | Who | Click | Say |
| --- | --- | --- | --- |
| 0:00 | — | Home page | "Once money reaches an NGO, its trail is lost. TrustLedger makes the software enforce accountability in 5 steps." Point at the 5 boxes, the totals and the Trust Score. |
| 0:30 | Coordinator `coord@demo.org` | Post a need → fill form → Post. Use a fresh sample: "Rain cover for a hut", beneficiary "Anil Kumar", phone **9000012345**, village "Uttarahalli", item "Tarpaulin" 2 × ₹900, press "Use my location" | Step 1: "A field worker posts a real need with location and costs." (Don't reuse a seeded phone like 9876543221 or 9900112233: that is flagged as a duplicate, which is the TL-0008 story.) |
| 1:00 | Admin `admin@demo.org` | Today → the new need is green → Approve | Step 2. Point at TL-0008 in red: "Same beneficiary phone as a need we already funded, caught automatically." |
| 1:30 | Donor `donor@demo.org` | Needs → TL-0006 → Pay ₹500 → demo gateway → Success → receipt | Step 3: "The money is locked to this need. The payment signature is checked before it counts." Scan the QR on the receipt with a phone → trail page. |
| 2:15 | Admin | Today → TL-0005 is bought; Coordinator → Collect proof on TL-0005 → photo → Send code → SMS inbox → enter code | Step 4: "The family, not the volunteer, confirms with a code on their phone. No phone? A village witness, or a paper slip that an admin must check." |
| 3:00 | Admin | Today → TL-0004 red: "photo 17.8 km from the village" → try Verify & close → blocked. TL-0003 green → Verify & close | Step 5: "Fraud is blocked by the system, clean cases close in one click." |
| 3:40 | Admin | Tamper demo → "Inflate a donation" → ledger turns red at the exact entry → Undo → green | "A dishonest insider edits the database directly. The chain breaks at that entry. Like a blockchain, without a blockchain." |
| 4:20 | Public | Dashboard, Trust score, a case page with masked beneficiary | "Anyone can audit. Personal data is masked under the DPDP Act." |
| 4:45 | — | — | "Free, open-source stack any grassroots NGO can run. SDG 16: accountable, transparent institutions." |

Backup: if anything fails live, restart the server (demo data reloads) or play the recorded video.
