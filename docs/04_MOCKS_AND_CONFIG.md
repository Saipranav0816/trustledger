# 04 — MOCKS AND CONFIG: what is demo data, and what real setup replaces it

> Handoff document 4 of 4. Keep this current: every time a stand-in (mock, demo, simulated or
> seeded data) is added or removed, update this table in the same commit.
> Settings live in `.env` (copy `.env.example`). `.env` is never committed.

## Summary table

| # | Stand-in used now | Where in the code | How to switch to real | `.env` variables |
| --- | --- | --- | --- | --- |
| 1 | **In-memory database** (mongomock). Data is lost when the server restarts. | `app/db.py` (`get_db()`), default in `app/config.py` | Install MongoDB locally or create a free MongoDB Atlas M0 cluster, then set the URL. Nothing else changes. | `MONGO_URL=mongodb://localhost:27017` or `mongodb+srv://USER:PASS@cluster.../`; `MONGO_DB=trustledger` |
| 2 | **Demo payment gateway** ("DEMO PAYMENT · NO REAL MONEY" screen with Success/Failure). Used because the team has no Razorpay keys (Razorpay needs a PAN). | `app/core/donations/service.py` (`gateway()`, `_secret("demo")`, `demo_sign()`, local `order_demo_…` ids), `app/core/donations/router.py` (`/donate/demo/...`), templates `demo_checkout.html`, `demo_return.html` | Get Razorpay **Test Mode** keys (dashboard.razorpay.com → Test Mode → API Keys) and set both keys. With `PAYMENT_MODE=auto` the real Razorpay Checkout is used automatically. Live money needs Razorpay KYC and live keys (out of scope). | `PAYMENT_MODE=auto` (or `demo` / `razorpay`), `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` |
| 3 | **Simulated SMS** for delivery codes (to the beneficiary or a village witness). Messages are stored and shown on `/sms-inbox` (staff only, labelled simulated). | `app/core/proofs/service.py` → `send_sms()` is the single place an SMS is "sent"; page `/sms-inbox` in `app/core/proofs/router.py`, template `sms_inbox.html` | Replace the body of `send_sms(to, text, case_code)` with a call to an SMS provider (e.g. MSG91, Twilio, Fast2SMS; all paid or need DLT registration in India). Keep writing to `sms_inbox` as an audit copy if wanted, and hide the `/sms-inbox` nav link. Not built because the team rule is no paid APIs. | none yet (would be e.g. `SMS_API_KEY`, `SMS_SENDER_ID`) |
| 4 | **Demo user accounts** created on startup: `admin@demo.org`, `admin2@demo.org`, `coord@demo.org`, `donor@demo.org`, all with password `demo1234`. | `app/core/auth/service.py` (`DEMO_USERS`, `DEMO_PASSWORD`, `seed_demo_users()`), called from `app/main.py` when `AUTO_SEED=true`; also `python -m scripts.seed` | Set `AUTO_SEED=false`, create real staff accounts (a small admin "add staff" page is not built yet; for now insert via `create_user()` in a Python shell), and delete the demo users. Donors sign up themselves at `/register`. | `AUTO_SEED=true/false` |
| 5 | **Signing secret** default `dev-only-secret-change-me`. It signs login cookies, hashes OTPs, and derives the demo gateway secret. | `app/config.py` (`jwt_secret`) | Set a long random value (e.g. `python -c "import secrets; print(secrets.token_hex(32))"`). Changing it logs everyone out and invalidates codes already sent. | `JWT_SECRET` |
| 6 | **Uploads on local disk** (`uploads/` folder, gitignored). Lost on free hosts that wipe the disk. | `app/core/files.py` (`save_upload()`, `path_of()`), served by `/uploads/{name}` in `app/core/inventory/router.py` | For a demo, keep local disk. For real use, point `UPLOAD_DIR` at a persistent disk, or change `save_upload()` to write to object storage (S3, Cloudinary free tier). | `UPLOAD_DIR` |
| 7 | **Location and SMS links use localhost.** | `app/config.py` (`base_url`) | Set to the public URL after deploying (used in links inside messages). | `BASE_URL=https://your-app.onrender.com` |
| 8 | **Test data in automated tests**: fake Razorpay order creation, fixed test secret, generated photos with fake GPS. | `tests/conftest.py` (`fake_razorpay`, `sign()`, `jpeg_with_gps()`, `make_png()`) | Test-only; never used by the running app. No change needed. | set inside `tests/conftest.py` |
| 9 | **Spot-check rate** 1 in 10 and **auto-approve off**. Not mock data, but demo-friendly defaults. | `app/config.py`, `app/core/proofs/service.py` (`close()`), `app/core/cases/service.py` (`_maybe_auto_approve()`) | Tune for real use. | `SPOT_CHECK_RATE=0.1`, `AUTO_APPROVE_MAX=0` (e.g. `5000`) |
| 10 | **OpenStreetMap map tiles from the internet.** (Tailwind CSS and Leaflet are now served locally from `app/static/`.) Maps show grey with no internet. | `app/features/dashboard/templates/dashboard.html`, `app/features/myimpact/templates/myimpact.html` | Fine for real use (free). For a fully offline venue, accept a blank map. | none |

## Not mock, but needs real values before a public demo
- `MONGO_URL` (row 1), `JWT_SECRET` (row 5), `BASE_URL` (row 7), `AUTO_SEED=false` after creating real staff (row 4).

| 11 | **Email alerts off** unless Gmail SMTP is set; donors still get the in-app 🔔 bell. | `app/features/notify/listeners.py` (`_send_emails()`) | Create a Gmail app password (Google Account → Security → 2-Step Verification → App passwords) and set both values. | `SMTP_USER`, `SMTP_APP_PASSWORD`, `BASE_URL` (links in emails) |
| 12 | **Nightly ledger anchor skipped** until GitHub has a database secret. Mongomock data can't be anchored. | `scripts/anchor.py`, `.github/workflows/anchor.yml` | Use a real MongoDB (row 1), then add repo secret `MONGO_URL` (ideally a read-only user) under GitHub → Settings → Secrets and variables → Actions. Run once by hand from the Actions tab. | GitHub secrets `MONGO_URL`, optional `MONGO_DB` |

| 13 | **Admin 2FA off** by default so demo logins are quick. | `app/features/twofa/`, `app/config.py` (`features`) | Add `twofa` to `FEATURES`; each admin scans the QR once with an authenticator app. | `FEATURES=...,twofa` |
| 14 | **Signing keys are generated automatically** and encrypted with a key derived from `JWT_SECRET`. | `app/features/signatures/__init__.py` (`key_for()`) | Set a strong `JWT_SECRET` before real use; changing it later makes old private keys unreadable (old signatures stay checkable with the stored public keys). | `JWT_SECRET` |

| 15 | **Demo data**: 9 sample needs with made-up beneficiaries, 2 planted frauds, 2 extra donor accounts (`arjun@demo.org`, `meera@demo.org`), 3 witnesses, demo payments. Loaded at startup if there are no needs. | `app/demo.py` (`seed_demo()`), called from `app/main.py` | Set `DEMO_DATA=false` before the first start on a real database (it never loads if needs already exist). | `DEMO_DATA=true/false` |
| 15b | **Demo venue location** for TL-0005 (default RNSIT Bengaluru). | `app/config.py`, `app/demo.py` | Set to the presentation venue. Not used when `DEMO_DATA=false`. | `DEMO_SITE_LAT`, `DEMO_SITE_LNG` |
| 16 | **Tamper demo page** that edits the database directly. | `app/core/demo_tools.py`, nav "Tamper demo" | Set `DEMO_TOOLS=false` for any real deployment. | `DEMO_TOOLS=true/false` |

## Quick checks
- Which payment gateway is active? Open any approved need as a donor: "DEMO PAYMENT MODE" means the demo gateway.
- Which database? If data disappears after restarting the server, it is still the in-memory one.
