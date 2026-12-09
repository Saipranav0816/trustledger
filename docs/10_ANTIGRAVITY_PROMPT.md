# 10 — Prompt for Antigravity: user-perspective test and demo

Copy everything below the line into Antigravity.

---

You are testing **TrustLedger**, a web app for an NGO donation hackathon demo (SDG 16). The **internal tests are already done and all pass**: 108 automated tests plus a 63-point end-to-end check (see `docs/09_INTERNAL_TEST_REPORT.md`). **Do not re-run or rewrite the unit tests, and do not change code.** Your job is to use the app **like real people would**, in a real browser, on the live site, and then show me a demo.

**Repo:** github.com/Saipranav0816/trustledger, branch `claude/project-thread-m75ra5`. Read `docs/01_PLAN.md` (sections 3 and 9), `docs/05_DEMO_SCRIPT.md` and `docs/08_TEST_GUIDE.md` first.

**Live site:** <PASTE YOUR https://….onrender.com ADDRESS HERE>. It sleeps after 15 minutes, so the first load can take about 1 minute.

**Logins (password `demo1234` for all):**
- `donor@demo.org` (Divya, donor)
- `coord@demo.org` (Kiran, field coordinator)
- `admin@demo.org` (Asha, admin)

One admin login is enough for the whole workflow. (`admin2@demo.org` exists only to show the "nobody approves or closes their own need" rule. Use it only for the optional rule check at the end.)

### What to do
1. **Start fresh only if I say so.** Data lives in MongoDB Atlas and does not reset on restart. The demo data has **6 needs**:
   - TL-0001: closed, with the full trail, ₹300 saved and the leftover moved to the General Fund
   - TL-0002: ready to close, all green
   - TL-0003: planted fraud, delivery photo 18 km away
   - TL-0004: bought, waiting for the live delivery
   - TL-0005: half funded, the target for the Live Wall and the General Fund
   - TL-0006: planted duplicate beneficiary
2. Walk the **5-step workflow end to end** as three different people, in three separate browser windows or profiles:
   1. **Need:** as the coordinator, post a need. Try the 🎤 voice box, or type the sentence and press "Fill the form". Use a new phone number such as 9000012345.
   2. **Approve:** as the admin, open Today and approve the need with a cap.
   3. **Donate:** as the donor, give to that need through the demo payment screen (press Success).
   4. Also as the donor, try **"💛 Give where it's needed most"** (General Fund).
   5. **General Fund:** as the admin, open the General Fund page and lock money to a need.
   6. **Buy:** as the admin, record the shop bill for **less than the estimate**, so "money saved" appears.
   7. **Deliver:** as the coordinator, collect proof (photo, send the code, read the code from the SMS inbox, enter it).
   8. **Close:** as the same admin (`admin@demo.org`), check and close the need. The leftover should move to the General Fund, and the donor's 🔔 bell should show each step.
   9. **Follow it:** as the donor, open the receipt. Check "Follow my rupee", "Watch my rupee travel" (the map), the QR code, the 80G receipt and My Impact.
3. Run the manual checks in `docs/08_TEST_GUIDE.md`, focusing on:
   - Stage 10: voice, items, fair price, Live Wall, tracker, WhatsApp, 80G
   - Stage 12: online checks
   - Stage 13: General Fund
   - Stage 14: the look and motion
   - Stage 15: money saved and leftover
4. **Phone view:** repeat the donor journey at phone size (390 px wide). Check the bottom tabs and the "More" menu.
5. **Ledger readability:** open `/ledger` as a public visitor. A first-time judge should understand each entry without knowing what a hash is. Check that no staff emails or family phone numbers appear.
6. **Tamper demo:** as admin, open Tamper demo, press "Inflate a donation", check that the ledger says "Something was changed at record #…", press Undo, and check that it says "Nothing has been changed" again.
7. **Optional rule check:** as `admin@demo.org`, post a need yourself and try to approve it. It must be blocked ("Separation of duties: you cannot approve a need you posted yourself"). Log in as `admin2@demo.org` to approve it.
8. **Live Wall:** open `/wall` and give ₹100 through its QR flow. The name should pop up within about 2 seconds.

### What to give me
- A **pass/fail table** for every step and check, with a screenshot for each failure. Say exactly what you clicked, what you expected and what happened.
- Anything that looks broken, confusing or ugly to a first-time judge, in plain English.
- Then **show me a demo**: a recorded walkthrough of `docs/05_DEMO_SCRIPT.md` (about 5 minutes) on the live site, with short captions.

### Rules
- Don't push code or change the database directly, except through the Tamper demo page (which has Undo).
- Payments are a labelled demo gateway, and no real money moves.
- SMS is simulated and appears on the SMS inbox page. Don't type real people's phone numbers.
- If something fails, report it. Don't fix it. I'll send fixes to the build thread.
