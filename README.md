# TrustLedger

NGO Donation and Resource Management System for the SDG 16 track. FastAPI + Jinja, MongoDB (or an in-memory demo database). Final website: branch `final-website`. Every donated rupee is locked to an approved need, nothing closes without proof, and every action is written to a tamper-evident ledger that anyone can verify.

**The 5 steps:** Need → Approve → Donate → Deliver → Close. Donors can pick a need, or "give where it's needed most" (General Fund): an admin locks that money to approved needs, and the donor follows every share.

Extras (each an add-on you can switch off in `FEATURES`): donor reviews, voice need entry in Kannada/Hindi/English, shared village item list, fair-price check, red flags (fake/reused photos, duplicates, overpricing), QR receipts and an animated rupee tracker, Live Wall for events, WhatsApp sharing, 80G receipts + yearly donation statement, alerts, My Impact card, concerns + Trust Score, staff signatures, admin 2FA.

## Run it (2 minutes)

```bash
git clone https://github.com/Saipranav0816/trustledger && cd trustledger
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload                           # open http://localhost:8000
```

No MongoDB, no internet and no payment keys are needed for the demo: it starts with an in-memory database, 6 sample needs (2 with planted fraud), 3 sample donor reviews, a clearly labelled demo payment screen and a simulated SMS inbox. Logins (password `demo1234`): `admin@demo.org`, `admin2@demo.org`, `coord@demo.org`, `donor@demo.org`, `arjun@demo.org`, `meera@demo.org`.

Tests: `python -m pytest -q`, then `python tests/e2e_internal_check.py`. Browser/user tests (needs a running local server and Playwright): `python scripts/frontend_visual_smoke.py`.

## Docs (read in this order)

1. [docs/01_PLAN.md](docs/01_PLAN.md): full project context and plan
2. [docs/02_BUILD_STAGES.md](docs/02_BUILD_STAGES.md): how each stage was built and how to check it
3. [docs/03_STATUS.md](docs/03_STATUS.md): what is done and where work stopped
4. [docs/04_MOCKS_AND_CONFIG.md](docs/04_MOCKS_AND_CONFIG.md): what is demo/mock data and the `.env` settings that make it real
5. [docs/05_DEMO_SCRIPT.md](docs/05_DEMO_SCRIPT.md): the 5-minute judge demo, click by click
6. [docs/06_DESIGN_PLAN.md](docs/06_DESIGN_PLAN.md): the proposed warm, phone-friendly look (preview in `docs/design/`)
7. [docs/07_DEPLOY_GUIDE.md](docs/07_DEPLOY_GUIDE.md): put it online free (Atlas + Render), demo-morning checklist
8. [docs/08_TEST_GUIDE.md](docs/08_TEST_GUIDE.md): every manual test case, stage by stage (automated: `python -m pytest -q`)
9. [docs/09_INTERNAL_TEST_REPORT.md](docs/09_INTERNAL_TEST_REPORT.md): internal test results (108/108 + 63/63 end-to-end)
10. [docs/10_ANTIGRAVITY_PROMPT.md](docs/10_ANTIGRAVITY_PROMPT.md): prompt for user-perspective testing and the demo

## Deploy (free)

Render free web service + MongoDB Atlas free cluster. Click-by-click guide and demo-morning checklist: [docs/07_DEPLOY_GUIDE.md](docs/07_DEPLOY_GUIDE.md). `render.yaml` deploys branch `final-website` with auto-deploy on every push. Uploaded photos and bills are stored in MongoDB (`FILE_STORE=db`) because Render's free disk is wiped on restart.

Secrets (`.env`) are never committed.
