# 05 — DEMO SCRIPT (about 6 minutes, live site, built-in demo data)

Live site: **https://trustledger-vjs2.onrender.com**. All passwords: **`demo1234`**. What to *say* and the judges' questions are in `11_EXPLAIN_AND_QA.md`.

## A. Before the demo (start 30 minutes early)

1. **Render → your service → Manual Deploy → Restart service.** The site runs on the in-memory database, so a restart reloads fresh demo data. **Don't restart after you start rehearsing on stage,** because it wipes anything done live.
2. Open `/health`. It should show `"ok": true` and the latest commit.
3. **Keep it awake:** keep one tab open and refresh it every few minutes, or use the UptimeRobot ping on `/health`. The free plan sleeps after 15 minutes idle, and **waking it also resets the data**.
4. Check the fresh data: on `/needs` you should see TL-0004 and TL-0005 open and TL-0001 under closed. As admin, **Today** shows TL-0002 green, TL-0003 red, TL-0004 waiting for delivery and TL-0006 red.
5. Gemini: open `/aiprice/status`. It should show `"enabled": true`. Press the button once to warm it up.
6. Have ready a **fresh photo taken today at the venue** with your phone camera (location on). Don't reuse a photo, or it gets flagged as reused.
7. **Browser location must be allowed** on the coordinator laptop or phone. The delivery for TL-0004 is placed at RNSIT. If you are presenting somewhere else, tell the build thread before the demo.

## B. Who sits where

| Screen | Login | Tabs to open |
| --- | --- | --- |
| **Laptop 1 (projector)** | `admin@demo.org` | Tab 1: **Today** (`/admin`). Tab 2: **Live Wall** (`/wall`). Tab 3: **Ledger** (`/ledger`). |
| **Laptop 2** | `coord@demo.org` | **Post a need** (`/coordinator`) |
| **Laptop 3** | `donor@demo.org` | **My donations**, plus the home page |
| **A judge's phone** | none | scans the QR on the Live Wall |

## C. The run (one family's story in 5 steps)

| # | Time | Screen | Do this | Say this |
| --- | --- | --- | --- | --- |
| 0 | 0:00 | Projector: home | Show the 5 step boxes, the totals and the Trust Score card | "When you donate, your money disappears into a pot. TrustLedger locks every rupee to one real family and won't close it without proof." |
| 1 | 0:30 | Laptop 2 | Post a need → 🎤 → say "*name Anil Kumar, phone 90000 12345, village Uttarahalli, 25 kg rice and 2 blankets*" → the form fills → point at the **fair-price check** → press **✨ Ask Gemini for a second opinion** → "Use my location" → **Post** | "**Step 1, Need.** The field worker just speaks. Prices are checked by our rules, and Gemini gives a second opinion, labelled as an AI estimate." |
| 2 | 1:15 | Projector: Today | The new need is green → **Approve**. Point at **TL-0006 in red** (same phone as TL-0001) | "**Step 2, Approve.** Duplicates are caught automatically, and nobody can approve their own need." |
| 3 | 1:45 | Projector: Live Wall | A judge scans the QR, types their first name and presses **Give ₹100** → their name pops up on the wall within 2 seconds | "**Step 3, Donate.** Your ₹100 is locked to TL-0005. It can't be spent on anything else." |
| 3b | 2:15 | Laptop 3 | My donations → the TL-0001 receipt → **Watch my rupee travel** | "Follow any rupee: donor, NGO, shop, village, with proof at every stop." |
| 4 | 2:40 | Laptop 2 | **Collect proof** on TL-0004 → upload today's venue photo → **Send code** → open **SMS inbox** (simulated) → type the code | "**Step 4, Deliver.** The *family* confirms with a code on their phone. No phone? A village witness, or a paper slip that an admin must check." |
| 5 | 3:30 | Projector: Today | Open **TL-0003** (red: photo ~18 km from the home) → try **Verify & close** → it's blocked. Open **TL-0002** (green) → **Verify & close** | "**Step 5, Close.** Fraud is blocked by the system, and clean cases close in one click." |
| 6 | 4:10 | Projector: Admin → **Tamper demo** | **Inflate a donation in the database** → Ledger tab → **Check nothing was changed** → red "Something was changed at record #…" → back → **Undo all changes** → green again | "A dishonest insider edits the database directly. The record book shows exactly where. It's tamper-evident, with no blockchain needed." |
| 7 | 4:50 | Projector | **Trust Score** page, then a need page with the masked name | "Donors can see which NGO to trust, and NGOs see how to earn it. Personal data is masked under the DPDP Act." |
| 8 | 5:20 | (optional) Projector | Today → **Share the General Fund** → lock money to "Closest to fully funded" | "Can't choose a family? Give to the General Fund. Every share is still locked and traceable." |
| 9 | 5:40 | — | — | "Free, open-source and ₹0 to run. Any small NGO can use it. SDG 16: accountable institutions." |

## D. If something goes wrong

| Problem | Fix |
| --- | --- |
| The site takes 30–60 s to load | It was asleep. Keep talking (the problem slide), then refresh. The data was reset, which is fine. |
| Voice doesn't fill the form | Use Chrome or Edge and allow the microphone. Otherwise just type it: "the form works either way". |
| Gemini shows an error | Say "it's an optional second opinion", and point at the rule-based fair-price check, which works offline. |
| The delivery photo is flagged as far away | Browser location was off or the laptop's location is imprecise. Use the phone as the coordinator, or show TL-0003's flag as the fraud example and move on. |
| A judge's phone can't open the wall | Give from Laptop 3 instead (TL-0005 → Give ₹100). |
| The ledger stays red after the tamper demo | Press **Undo all changes** on the Tamper demo page. |
| The site is down | Play the backup video. |
