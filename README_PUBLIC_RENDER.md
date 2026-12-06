# Public Archive Fix V1.1 — existing Render service repair

**For the already deployed service** `air-pollution-ml-api-1` (not the original Render ML API):

1. Extract `Air_Pollution_Government_Public_Render_v1_1.zip`.
2. From Anaconda Prompt open `C:\\Users\\TECH-GENIUSES\\air-pollution-ml-api`.
3. Run `git switch government-public-render` and verify `git branch --show-current`.
4. Copy the contents of the extracted *inner project folder* (where `web_api.py` is)
   into the Git repository root; do NOT delete its `.git` folder.
5. Execute `git add -A`, `git status`, `git commit -m "Fix public archive status and browser cache"`,
   then `git push origin government-public-render`.
6. Only the NEW Render service should redeploy. Its Start Command must be
   `uvicorn web_api:app --host 0.0.0.0 --port $PORT`; branch `government-public-render`.
7. After the deployment is Live, check `/api/health`: expected
   `version: 5.3.2-government-public-archive`, `mode: public-read-only`,
   `archive.connected: true`, `archive.counts.stations: 570`,
   `archive.counts.readings: 3990`.
8. Hard reload website with Ctrl+Shift+R, or open it in an Incognito window.

**Why this fix:** Public mode always reads the bundled local read-only SQLite
archive even if stale MySQL environment variables exist. Updated frontend
asset URLs prevent cached V5.3 JavaScript showing “MySQL not connected.”

**PM2.5 data availability:** The 570-station archive is not the live PM2.5 feed.
Modelled pollutant graph values need the separate Open-Meteo/CAMS service to
respond. To distinguish an archive problem from a provider problem, compare:
`/api/stations` (should have 570 rows) and
`/api/live?lat=17.385&lon=78.4867` (modelled provider data). If `/api/live`
returns 503, the API response and Render logs contain the upstream error; do
not display a fabricated PM2.5 concentration.

---

# Render Public Archive V1.1 — deployment repair

**V1.1 cache and database safeguard.** This build fixes a case where the public page could display an older V5.3 JavaScript bundle with a misleading "MySQL not connected" banner. All browser assets now use a new version string and the HTML response is not cached. The public branch is **always** backed by the bundled, read-only archive, even if an older Render environment variable is present. It still uses the historical 50 km coverage rule for XGBoost forecasts.

Check after deployment:
- `https://air-pollution-ml-api-1.onrender.com/api/health` must contain `version: 5.3.2-government-public-archive`, `archive.connected: true`, `archive.mode: public-read-only`, `archive.counts.stations: 570`, `archive.counts.readings: 3990`.
- `/api/summary` must display 3,990 records.
- `/api/live?lat=17.385&lon=78.4867` is **separate**: modelled PM2.5 is supplied by Open-Meteo/CAMS over the network. If it returns 503, the environmental provider request is unavailable; the app will accurately show N/A instead of making up a reading. The bundled government archive cannot replace real-time modelled PM2.5.
- Force-refresh your browser with Ctrl+Shift+R after deployment, or use an Incognito window.

The local V5.3/Render ML-API `main` branch should remain unchanged.

## Upload V1.1

1. `cd /d "C:\\Users\\TECH-GENIUSES\\air-pollution-ml-api"`
2. `git switch government-public-render`
3. Extract this V1.1 ZIP, open the folder containing `web_server.py`, and copy its contents into the GitHub repository folder. Replace matching files. **Keep `.git`**, and do not copy private environment files.
4. Run `git add -A`, review `git diff --cached --name-only`, `git commit -m "Fix public archive and browser cache"`, `git push origin government-public-render`.
5. Render new service `air-pollution-ml-api-1` should deploy the latest commit from `government-public-render` with build `pip install -r requirements_render.txt`, start `uvicorn web_api:app --host 0.0.0.0 --port $PORT`, and Root Directory blank.
6. Retest `/api/health` and `/api/live` above.

---

# Air Pollution Intelligence — Public Render edition

This is a **separate public, read-only branch** based on Government Final V5.3.
It serves the complete Government HTML/JS + FastAPI dashboard with the included
`migration/legacy_sqlite_backup.db` (570 stations, 3,990 archived readings, one government snapshot).
**Visitors do not need MySQL, Anaconda, or Python.** There is no external database service to configure.

**Critical limitations:** The bundled file is an archived CPCB/OGD snapshot, not a live station sensor feed; original units/averaging periods were not independently verified. Open-Meteo/CAMS hourly concentrations are modelled environmental data and need network availability. XGBoost next-hour PM2.5 inference uses the local saved model, modelled inputs, and a historical 50 km screening rule. It is an experimental forecast, not an operational government prediction. Anomaly flags, SHAP and clusters are historical research artifacts.

## Why investigation notes are read-only

The local MySQL version supports full investigation note CRUD. Because public visitors have no authentication, this public demo deliberately **disables adding, editing, and deleting notes** (API returns 403). It displays archive export tools in that page instead. Do not use a public unauthenticated CRUD interface with a government-style investigation log.

## Step A — Upload safely to GitHub (do NOT change main)

1. On your laptop, open Anaconda Prompt and run:

```bat
cd /d "C:\Users\TECH-GENIUSES\air-pollution-ml-api"
git switch government-final-v5.3
git switch -c government-public-render
```

2. Extract the **Air_Pollution_Government_Public_Render_v1.zip** download. Open the inner folder containing `web_server.py` and copy **its contents** to the `air-pollution-ml-api` folder. Replace files when asked. **Never delete the `.git` folder.** Don't upload private `.env` files or credentials.
3. Return to Anaconda Prompt:

```bat
git branch --show-current
git status
git add -A
git diff --cached --name-only
git commit -m "Add database-free public Government demo for Render"
git push -u origin government-public-render
```

Check that the branch shows `government-public-render` and the staged files don't contain credentials. Do **NOT** create a pull request to merge into `main`. Your existing Render ML API stays on `main`.

## Step B — Create a SECOND Render Web Service

1. Go to https://dashboard.render.com > **New > Web Service**.
2. Connect GitHub repository `RehaanAhmed33/air-pollution-ml-api`.
3. For this **new service only**, choose **branch `government-public-render`**. Do **not** edit the existing `air-pollution-ml-api` service.
4. Enter:
   - **Name:** `air-pollution-government-demo` (if available)
   - **Language / Runtime:** Python 3
   - **Root Directory:** leave blank (repo root)
   - **Build Command:** `pip install -r requirements_render.txt`
   - **Start Command:** `uvicorn web_api:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** Free (if your account has enough allowance; otherwise choose a plan you are comfortable with)
   - **Environment Variable:** `PUBLIC_DEMO` = `1`
   - **Python version:** `.python-version` in repo requests Python 3.13
5. Click **Deploy Web Service**. When deployment succeeds, Render gives a new `https://...onrender.com/` URL.
6. Visit `/api/health`. Its JSON should report `mode: public-read-only`, `connected: true`, `stations: 570`, and `readings: 3990`. Then check `/` and the station map in a private/incognito browser window.

**Free-plan caution:** Render free web services spin down when idle, start slowly on the next visit, and can have resource limits. The large scientific Python stack may need additional memory if the free instance runs out. External Open-Meteo requests need access to their public APIs. This build was tested offline with FastAPI and Python but it has not been deployed to your Render account or verified against the live provider from this environment.

## Local smoke test of the public edition (optional)

```bat
cd /d "C:\path\to\Air_Pollution_Government_Public_Render_v1"
set "PUBLIC_DEMO=1"
python -m pip install -r requirements_render.txt
python web_server.py
```

Open http://127.0.0.1:8000 (do not run your local V5.3 service at the same time).

## Do not expose these in GitHub

- MySQL credentials, .env, API keys, private research notes, personal information.
- The SQLite bundle contains only the pre-existing imported archive, not your local MySQL user-created investigation notes.
