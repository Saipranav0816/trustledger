# 09 — Internal test report (Wed 9 Dec 2026, ~9:45 PM IST)

The internal tests were run in the cloud on branch `claude/project-thread-m75ra5`, using the in-memory database. User-perspective testing on the live site is done separately (see `10_ANTIGRAVITY_PROMPT.md`).

## Result: all green

> Re-run Wed 9 Dec ~11:45 PM IST after the plain-language ledger and the 6-need demo data: still 108/108 and 63/63.

| Check | Result |
| --- | --- |
| Automated test suite (`python -m pytest -q`): every stage, core and add-ons | **108 / 108 pass** |
| End-to-end check on fresh demo data (`python tests/e2e_internal_check.py`) | **63 / 63 pass** |
| Ledger "Verify" on fresh demo data, after General Fund sharing, and after undoing a tamper | green |
| Tamper test: editing a General Fund gift in the database | caught (Verify red) |
| Add-on errors logged during the run | none |

## What the end-to-end check covers
- **Every main page opens (status 200) for every role:**
  - Public: 13 pages
  - Donor: 7 pages
  - Coordinator: 4 pages
  - Admin: 12 pages, including Today, General Fund, Stock, Flags, Concerns, Tax, Witnesses, Tamper demo, Live Wall, Items, Prices and Signatures
- **General Fund:**
  - A donor gives ₹1,000 through the demo gateway, and the signature is verified.
  - The receipt says "Not shared yet", and My donations lists the gift.
  - A donor cannot open the admin fund page.
  - Today shows the "Share the General Fund" task.
  - Sharing above a need's remaining cap is refused.
  - Sharing ₹3,500 works, uses the oldest gifts first, and the need's raised total goes up by exactly ₹3,500.
  - The share's trail and map open.
  - The donor gets an alert that names the General Fund gift.
- **Money saved and leftover:**
  - TL-0001 shows "₹300 saved" and "leftover moved to the General Fund".
  - Home shows the "Saved by smart buying" total.
  - The dashboard shows the General Fund line.
- **Other add-ons:**
  - Live Wall: no shares or leftovers are shown as new gifts.
  - 10BD tax CSV: the fund gift is listed as "Others", and there is no leftover row.

## Bugs found and fixed
1. **Real bug: General Fund share alert.** When an admin shared fund money, the donor's alert said "Your ₹X is locked to TL-…" instead of "The NGO locked ₹X of your General Fund gift CN-… to TL-…". Two lines had never been saved. Fixed in `app/core/fund/service.py` and `app/features/notify/listeners.py`, and a test was added (`tests/features/test_savings.py::test_donor_alert_names_general_fund`).
2. **Out-of-date tests (the app was right).** These tests still looked for wording from before the new look:
   - "Pay with Razorpay" is now "Give now".
   - "DEMO PAYMENT MODE" is now "Demo payment mode".
   - "NO REAL MONEY" is now "no real money".
   - "Razorpay test keys not configured" is now "Payments are not set up on this server".
   - "open red flag" is now "open flag".
   - "public concern(s) waiting" is now "public question".
3. **Date-dependent test photo.** The test helper stamped every photo "9 Dec 10:00 IST". Once the clock passed that time, needs created in the test were newer than the photo, so the (correct) PHOTO_TOO_OLD rule fired. The helper now stamps the current time.
4. **Test updated for the team's leftover decision.** A need bought for ₹1,400 of ₹1,500 now also sends a "Leftover" alert (₹100 moved to the General Fund) after "Closed".

## Not covered here (left to the user-side walkthrough)
- Real browsers on the live Render + Atlas site (3 laptops, phones, Live Wall QR over mobile data).
- Voice input (needs a real microphone and Chrome).
- Road routes on the rupee tracker (this cloud sandbox can't reach the free OSRM server; it falls back to straight lines here).
- Gmail alerts (no SMTP set), and real Razorpay (no keys; the demo gateway is used).

## Stage 17 re-test (Thu 10 Dec, ~12:30 AM IST)
Team rule: test only what the change touches. Ran the related test files: demo, P1/P2/P3 features, ladder and inbox, donations, fund, inventory, cases and ledger, proofs, auth, fair price, tracker, WhatsApp, catalog, voice and savings. **102 passed.** Then ran the end-to-end check: **63/63.** Also checked the new seed directly:
- the states are CLOSED, PROOF_SUBMITTED ×2, ALLOCATED, FUNDING and PENDING
- the open flags are only the two planted ones
- Verify is green
- the Trust Score is 90

One bug was found and fixed: the demo bill picture came out empty.
