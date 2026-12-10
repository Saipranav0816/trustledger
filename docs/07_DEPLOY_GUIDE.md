# 07 — Put TrustLedger online (free): Atlas + Render, click by click

Both services are free with no card: **MongoDB Atlas Free cluster** keeps the data, and a **Render free web service** runs the app. Every push to the branch `claude/project-thread-m75ra5` redeploys the site by itself in about 2 to 3 minutes. The data stays in Atlas through redeploys.

Free plan limits (checked 9 Dec 2026):
- **Render:** the site sleeps after 15 minutes with no visitors, and the first visit after that takes about 1 minute to wake. It has 750 free hours a month. The disk is wiped on every restart, so uploaded photos and bills are stored in MongoDB (`FILE_STORE=db`).
- **Atlas:** 0.5 GB of storage, which is plenty for the demo. A cluster that has no connections for 30 days is paused.

---

## Part A — MongoDB Atlas (about 10 minutes)

1. Open https://www.mongodb.com/cloud/atlas/register and sign up. "Sign up with Google" is fine.
2. Answer the welcome questions however you like. When it asks you to deploy a cluster, choose **Free** (M0).
   - Provider: **AWS**.
   - Region: **Mumbai (ap-south-1)**.
   - Name: leave it as `Cluster0`.
   - Click **Create Deployment**.
3. The "Connect to Cluster0" box appears and asks for a database user.
   - Username: `tluser`.
   - Click **Autogenerate Secure Password**, then **Copy**, and paste it into Notepad. Use a password with only letters and numbers, so the link does not break.
   - Click **Create Database User**.
4. Click **Choose a connection method** → **Drivers**. Copy the string that starts with `mongodb+srv://` into Notepad.
5. Edit the string in Notepad:
   - Replace `<db_password>` with your password, without the `< >`.
   - Add `trustledger` right after `.mongodb.net/`.
   - The final string looks like this: `mongodb+srv://tluser:Ab12Cd34@cluster0.abcde.mongodb.net/trustledger?retryWrites=true&w=majority&appName=Cluster0`
6. In the left menu, open **Security → Network Access** (some layouts call it **Database & Network Access → IP Access List**).
   - Click **Add IP Address** → **Allow access from anywhere**. The address field shows `0.0.0.0/0`.
   - Click **Confirm**. Render's address changes, so this is needed.

## Part B — Render (about 10 minutes)

1. Open https://dashboard.render.com and choose **Sign in with GitHub**. Allow Render to see the `trustledger` repo. If it asks, pick "Only select repositories" → `trustledger`.
2. Click **+ New** → **Web Service** → pick `Saipranav0816/trustledger`.
3. Fill in the form:
   - **Name:** `trustledger`. The site address will be `https://trustledger.onrender.com`, or that name with a few extra letters if it is taken.
   - **Language:** Python 3.
   - **Branch:** `claude/project-thread-m75ra5`. Do not use main.
   - **Region:** Singapore, the closest to India.
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** Free.
4. Under **Environment Variables**, click **Add Environment Variable** for each row:

   | Name | Value |
   | --- | --- |
   | `PYTHON_VERSION` | `3.12.7` |
   | `MONGO_URL` | the Atlas string from Part A step 5 |
   | `MONGO_DB` | `trustledger` |
   | `JWT_SECRET` | any long random text, at least 32 letters and numbers |
   | `FILE_STORE` | `db` |
   | `PAYMENT_MODE` | `demo` |
   | `DEMO_DATA` | `true` |
   | `DEMO_TOOLS` | `true` |
   | `ROUTING` | `osrm` |

5. Open **Advanced**:
   - **Health Check Path:** `/health`.
   - **Auto-Deploy:** On Commit (Yes).
6. Click **Deploy Web Service**. Watch the log until it says `Your service is live`. The first build takes about 3 to 5 minutes.
7. Copy the address at the top of the page (`https://….onrender.com`). Go to **Environment**, add `BASE_URL` set to that address with no `/` at the end, and click **Save, rebuild and deploy**. QR codes, the Live Wall and share links use this address.

Another way to do the same thing: **+ New → Blueprint** reads `render.yaml`. It asks only for `MONGO_URL` and `BASE_URL`, and makes `JWT_SECRET` for you.

## Part C — Check it works (5 minutes)

1. Open `https://YOUR-APP.onrender.com/health`. It should show `{"ok":true}`.
2. Open the home page. The 9 sample needs appear. They are loaded once, only when the database has no needs, so a redeploy never wipes or duplicates them.
3. Log in as `admin@demo.org` / `demo1234`. Open any need with a photo and check that the photo shows.
4. Go to **Settings → Restart service** in Render, or push any change. Then open the same photo again. If it still shows, it is stored in Atlas.
5. On the three laptops, open the same address:
   - Laptop 1: donor `donor@demo.org`
   - Laptop 2: coordinator `coord@demo.org`
   - Laptop 3: admin `admin@demo.org`
   - The password is `demo1234` for all three.
6. On a phone, open `/wall` from the admin laptop. The QR code must point to the `onrender.com` address. If it shows `localhost`, step B7 was missed.

## Keeping it awake (optional, free)

Scheduled GitHub Actions only run from `main`, so use **UptimeRobot**:
1. Sign up at https://uptimerobot.com (free).
2. Click **+ New monitor** → HTTP(s).
3. URL: `https://YOUR-APP.onrender.com/health`. Interval: 5 minutes.

This keeps the site awake all day and uses about 744 of the 750 free hours in a 31-day month. Turn the monitor off after the demo. Without UptimeRobot, open the site 5 minutes before the demo so it is awake.

## Demo-morning checklist (Thu 10 Dec)

- [ ] 30 min before: open the site on all 3 laptops and wait for the home page (wakes it up).
- [ ] Log in on each laptop: donor, coordinator, admin (`demo1234`).
- [ ] Footer link **Verify the ledger** shows green.
- [ ] Open `/wall` on the projector laptop. Scan its QR with a phone and check that the give page opens.
- [ ] Open one rupee tracker (`/track/TL-0001`). The road lines draw (the first load fetches them, later loads are instant).
- [ ] Phone hotspot ready as a backup if the venue Wi-Fi is bad.
- [ ] Backup video on a laptop and a pen drive, in case the internet fails.
- [ ] Do **not** push code on demo morning unless it is a fix. Each push restarts the site for about 2 minutes.

## Changing things after it is online

- **Push to the branch:** Render rebuilds and goes live in about 2 to 3 minutes. Data and photos in Atlas stay as they are.
- **Start the demo data fresh:** in Atlas, go to **Browse Collections** and drop the `trustledger` database. Then restart the service in Render. The sample needs and demo accounts load again.
- **Change a setting:** Render → **Environment** → edit → **Save, rebuild and deploy**.
- **Something broke:** Render → **Events** → pick the last good deploy → **Rollback**.


## If pages disagree (in-memory database)
With `MONGO_URL=mongomock` the data lives inside **one** server process. Keep **one worker**: set Render → Environment → `WEB_CONCURRENCY` = `1`, and Start Command `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`. Check `/health` a few times: `worker` and `started` must stay the same. If `started` changes, the site slept or restarted, and the data was reset.
