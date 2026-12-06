# Air Pollution Intelligence — Public Government Dashboard V1.1

**V1.1:** Fixed Render database status and browser cache. The public dashboard
always uses the read-only bundled government station archive (570 stations,
3,990 imported pollutant rows), without requiring MySQL on the server or visitors'
computers. External modelled pollutant readings still require Open-Meteo/CAMS.

Start with `README_PUBLIC_RENDER.md` for instructions to update the existing
`government-public-render` branch safely. Original local Government V5.3 and
the existing ML API `main` branch remain unchanged.

# Air Pollution Intelligence — Public Web Demo

**Government Final V5.3 · Render edition (read-only archived data, no MySQL required)**

See **[README_PUBLIC_RENDER.md](README_PUBLIC_RENDER.md)** for exact GitHub branch commands and Render Web Service settings. Public users can browse the Government dashboard, select archived stations nationwide, view modelled pollution trends, request experimental PM2.5 XGBoost forecasts, inspect historic anomaly/SHAP outputs, and export station snapshots. Investigation-note editing is **disabled** because the public demo has no authentication.

**The original college V5.3 with local MySQL CRUD remains separate** on the `government-final-v5.3` branch.

# Air Pollution Intelligence — Government Final V5.2

**Current build:** V5.2 merges Air Quality & Sources into Government Overview and replaces misleading single-dot archived charts with one-pollutant historical *modelled* lines plus a distinct raw archived snapshot value. See `README_CHANGES_V5_2.md` and `FINAL_QA_CHECKLIST_V5_2.md`. It preserves all V5.1 fixes.

# Air Pollution Intelligence — Government Final V5.1

**V5.1 location validation fix:** Entering (0,0) now produces an explicit out-of-region error. This applies to air quality, weather and forecasts and is enforced both in the browser and the API; the 50 km ML rule remains. See `README_COORDINATE_VALIDATION_V5_1.md`.

# Air Pollution Intelligence — Government Final V5

**Previous V5 search enhancement (retained):** One consistent city/station location search in the top header across all Government pages; Air Quality & Sources no longer has a duplicate external-geocoder search. Enter now preserves government-station choices rather than showing only two external matches. The station map retains its city/station/pollutant *filters*, and location selection, archived records, and local XGBoost forecasting remain available. See `README_UNIFIED_SEARCH_V5.md`.

# Air Pollution Intelligence — Government Edition (Final Candidate)

**Stakeholder: Indian government environmental monitoring and pollution-control teams only.**

**December 4 UI/forecast fixes:** See `FIXES_DECEMBER_4.md`. This release synchronizes the priority-area selection with location search, picks relevant archived stations, fixes stale dates, uses a non-CARTO map basemap, displays Dust on the overview, and uses the bundled XGBoost model for actual local inference.

This is the final Government-focused HTML/CSS/JavaScript + FastAPI + MySQL dashboard. The earlier Civilian/Researcher *audience choices* were removed. Government officials can still access technical model evaluation, anomaly investigations, and station research notes because they are relevant to government work.

**Quick launch (Windows):** after extracting the ZIP and opening Command Prompt or Anaconda Prompt inside the folder containing `web_server.py`, set your own MySQL environment variables, then run:

```bat
python -m pip install -r requirements_web.txt
python check_mysql.py
python web_server.py
```

Open <http://127.0.0.1:8000>. Read `README_WINDOWS_START.md` for copy-and-paste steps and troubleshooting. No previous migration is necessary if your MySQL database already has records.

## Main Government tools

| Page | Government workflow |
|---|---|
| Government Overview | Choose from **14 curated priority urban areas**, review seven modelled pollutants, weather, archived station coverage and historical anomalies |
| Monitoring Station Map | Interactive Leaflet map of archived government monitoring stations; select pins to inspect archived data |
| Archived Station Records | Select ONE pollutant; show actual imported snapshot value separately from a recent modelled hourly time-series at the station coordinates; export archived CSV only |
| Area Comparison | Compare stations, locations and pollutant records, respecting source limitations |
| PM2.5 AI Forecast | Project's XGBoost one-hour prediction, restricted to **within 50 km** of a training site |
| Anomaly Investigations | Historical candidate episodes, not confirmed pollution incidents |
| Model Evaluation & SHAP | Saved historical model-performance and explainability/clustering evidence |
| Government Investigation Notes | MySQL Create, Read, Update and Delete of **user notes**, not of the official archived readings |
| Sources & System Status | Database/API status, data-provenance distinctions and caveats |

## What the data **does not** mean

- Government CPCB/OGD records here are a **downloaded snapshot** stored in MySQL. Units and averaging periods were not verified at import; do not treat these raw numbers as compatible hourly ML features.
- Current pollutant/weather values are **Open-Meteo/CAMS modelled estimates**, not an authenticated CPCB sensor stream. Timestamps are provider-local and subject to availability.
- The **14 priority areas are chosen by the project team**. We did **not** calculate or verify population density or crowding.
- The possible-source panel uses exploratory rules (CO+NO₂, SO₂, coarse PM/dust, ozone with modelled solar context, high PM2.5 with weak wind). It makes **no confirmed causal attribution** and does **not** apply official CPCB categories to one-hour modelled values.
- The XGBoost model predicts **PM2.5 only**. This new version checks the 50 km screening rule **before** running inference; experimental live-input accuracy has not been independently validated.
- Historical anomaly flags are candidates for investigation, not verified emissions events. SHAP describes model associations, not physical causes.

## What's included

- Complete government web application (`web/`, `web_api.py`, `web_data.py`, `web_server.py`, `government_rules.py`).
- Existing Python model inference/services, API source, Streamlit legacy pages and regression tests.
- The **archived trained XGBoost bundle** at `ml_artifacts/xgboost_advanced.joblib` for academic reproducibility. The web app uses the bundled local model by default, avoiding Render cold-start timeouts. The remote XGBoost API is only a fallback when the local model file is missing. Install `requirements_web.txt` to use local inference. No RF retraining is required.
- Curated **saved research evidence** (`ml_artifacts/`): figures, SHAP statistics, clustering summaries, episode-review CSVs and model-comparison metrics. Large raw datasets, the ~191 MB Random Forest joblib and a nested ~85 MB results archive are excluded to make the submission portable.
- MySQL SQL schema, migration backup and diagnostics. **Never rerun migration on an already populated database.**

## Delivery and academic scope

This is a **single-stakeholder local demo application**, not a publicly secured government deployment. There is no login/role-based authorization; do not expose the service on a public network or insert real sensitive official notes. Default bind address is `127.0.0.1`. Documentation, screenshots of saved outputs and the final live demo should be reviewed by your team before submission.

See `CHANGES_FROM_V7_1.md`, `DEMO_SCRIPT.md`, `Government_Project_Presentation.pptx`, `EVALUATOR_SUMMARY.md` and `SUBMISSION_CHECKLIST.md`.
