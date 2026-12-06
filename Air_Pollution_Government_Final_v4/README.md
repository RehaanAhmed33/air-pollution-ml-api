# V4 station-selection update: interactive city filters, all matching station markers, exact coordinate details, archived records and direct PM2.5 XGBoost inference at selected station locations. Read `README_STATION_SELECTION_V4.md`.

# Air Pollution Intelligence — Government Final V3

**New in v3:** Autocomplete from curated cities plus MySQL archived stations, and a clickable map for specifying PM2.5 forecast coordinates. **Read `README_LOCATION_PICKER_V3.md` first.**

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
| Air Quality & Sources | Seven modelled pollutant concentrations, hourly PM2.5 changes, weather context and **possible pollution-source indicators** |
| Monitoring Station Map | Interactive Leaflet map of archived government monitoring stations; select pins to inspect archived data |
| Archived Station Records | Search and filter station pollutant records; retrieve timestamps and export CSV |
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
