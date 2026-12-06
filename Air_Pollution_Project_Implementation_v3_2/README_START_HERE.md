## V3 UPDATE — START HERE

Please read `README_V3_STATIONS.md` first for new CPCB-sourced monitoring data and modelled air-quality support. Launch with `python -m streamlit run air_quality_v3_dashboard.py`. This V3 package preserves the working V2 dashboard and evaluation scripts. It does **not** enable live XGBoost prediction from CPCB summaries.

---

# Air Pollution Intelligence — Version 2 Implementation

**Last assembled:** 26 November 2026  
**Submission deadline:** 3 December 2026  
**Status:** core evaluation + research dashboard + optional location/weather services coded; **live CPCB forecasting is NOT complete**.

## What this package does now

| Component | Status |
| --- | --- |
| Reproducible backtest from saved prediction CSVs | Implemented |
| Persistence baseline, same-row comparisons | Implemented |
| 24-hour seasonal-naive baseline from source hourly observations | Implemented |
| Timestamp / duplicate / leakage checks | Implemented |
| Flagged-episode summary and review queue (source-dependent) | Implemented |
| Dashboard to explore predictions, baselines and episodes | Implemented |
| Check nearest evaluated training-site coordinate and 50 km restriction | Implemented |
| Fetch Open-Meteo current weather by coordinates | Implemented; needs online access |
| Optional OpenAQ nearby-station lookup and latest-data display | Implemented; requires OPENAQ_API_KEY and coverage |
| Existing XGBoost `/predict` | Preserved in candidate replacement API |
| `/predict-raw` 16 raw fields + verified 168-hour history | Implemented |
| `/predict-location` (strict, with API weather and supplied verified pollutant readings/history) | Implemented, conditional |
| Automatically retrieve compatible live CPCB pollutant measurements | **Not completed**; original endpoint timed out |
| Automatically collect 168 uninterrupted hours at the same station | **Not completed**; latest-summary endpoints cannot guarantee this |
| Validated historical similarity imputation | **Not completed**; unvalidated estimates are NOT substituted |
| Guarantee of original R² using online inputs | **Not claimed** |

No saved model is retrained or overwritten in this package.

## Files

- `evaluate_saved_results.py` — audit and evaluate real saved forecasts and build seasonal baseline.
- `air_quality_v2_dashboard.py` — new Streamlit dashboard (does not overwrite existing app).
- `station_services.py` — weather + optional OpenAQ station source, distance check.
- `feature_builder.py` — deterministic feature generation and continuous-history check.
- `api/main.py` — candidate replacement for existing FastAPI `main.py` on Render.
- `api/feature_builder.py` and `api/station_services.py` — API dependencies.
- `api/training_site_coordinates.csv` — coordinates of 28 sites in uploaded saved test predictions (not an official station registry).
- `api/requirements.txt` — API package requirements. Use with caution; keep compatible working Render versions.
- `tests/test_project.py` — 15 offline tests with a **dummy mocked model**, not the saved real model.
- `example_evaluation/` — three small reports from uploaded old test predictions, for reference only.

## Windows installation and core evaluation

1. Extract the ZIP into `C:\Users\TECH-GENIUSES\Air_Quality_Project_V2`.
2. Open **Anaconda Prompt**.
3. Run:

```bat
cd /d "C:\Users\TECH-GENIUSES\Air_Quality_Project_V2"
python -m pip install -r requirements_dashboard.txt
python evaluate_saved_results.py --results "C:\Users\TECH-GENIUSES\final_project_results"
```

The evaluator looks for, in order:
- `test_predictions_final.csv` — preferred, saved final model results;
- `test_predictions.csv` — fallback, **labelled as a legacy saved model**;
- `validated_dataset.csv`, `AIR_cleaned_16_columns.csv`, or `AIR.csv` for seasonal measurements;
- `xgboost_test_predictions.csv` — optional XGBoost predictions on the same site/hour keys;
- `anomaly_episodes_final.csv` — final episode classifications; a non-final older episode file is labelled accordingly.

If it cannot find your historical source CSV, specify the correct location explicitly:

```bat
python evaluate_saved_results.py --results "C:\Users\TECH-GENIUSES\final_project_results" --raw-file "C:\path\to\validated_dataset.csv"
```

This writes **new** files under:

`C:\Users\TECH-GENIUSES\final_project_results\validation_v2`

including `metrics_same_rows.csv`, `metrics_available_rows.csv`, `test_predictions_with_baselines.csv`, `trained_coordinate_catalog.csv`, `anomaly_episode_review_queue.csv` (if episode source exists), and `audit.json`.

**No data or model file is overwritten except for the script's own previously generated `validation_v2` reports.**

## Start your dashboard

```bat
cd /d "C:\Users\TECH-GENIUSES\Air_Quality_Project_V2"
python -m streamlit run air_quality_v2_dashboard.py
```

The tabs show historical forecast scores/graphs, flagged episodes, nearest evaluated site and current weather, optional OpenAQ data, API status, and scientific limitations.

For station discovery, obtain an OpenAQ v3 API key from its own service and keep it private. In the same Anaconda Prompt session, use:

```bat
set OPENAQ_API_KEY=YOUR_KEY_HERE
python -m streamlit run air_quality_v2_dashboard.py
```

**Do not commit keys to GitHub or show them in screenshots.** Weather fetching does not need an OpenAQ key.

## Test without live internet

```bat
cd /d "C:\Users\TECH-GENIUSES\Air_Quality_Project_V2"
python -m unittest discover -s tests -v
```

Tests use weather-service mocks and a dummy model. This is not a real-world accuracy evaluation.

## Optional: prepare the Render API update

Your current API is already working. **Do not replace it until local dashboard and evaluation checks pass.** When ready:

1. Back up your GitHub `main.py`.
2. Copy `api/main.py` to the root of your existing GitHub repo as `main.py`.
3. Upload `api/station_services.py`, `api/feature_builder.py`, and `api/training_site_coordinates.csv` to the repo root.
4. Preserve `xgboost_advanced.joblib` unchanged.
5. Keep the existing working `requirements.txt` and ensure it includes `requests`, `fastapi`, `pydantic`, `numpy`, `pandas`, `joblib`, `xgboost`, and `scikit-learn` with compatible versions. **Don't upgrade everything blindly.**
6. Render auto-deploys from GitHub if configured; confirm `/health`, `/features`, `/weather`, `/coverage`, `/nearby-stations`, `/predict` and `/predict-raw` in `/docs`.
7. `/predict-location` is strict and accepts **real hourly history plus station pollutant data**; it fetches weather but does not silently fetch or invent unsupported pollutant values.

You can use the original start command:

```bat
uvicorn main:app --host 0.0.0.0 --port 8000
```

On Render continue using `--port $PORT`.

`/nearby-stations` needs `OPENAQ_API_KEY` as a Render environment variable and may return HTTP 503 if the key/provider is unavailable. OpenAQ station listings do not by themselves establish CPCB ownership.

## Scientific acceptance rules implemented

- Location > **50 km** from all evaluated training coordinates: refuse the strict forecast (conservative heuristic, not a validity guarantee).
- User-requested location > **25 km** from the specified station: refuse the strict forecast.
- Current station measurement more than **1 hour** away from the model observation time: refuse.
- Weather observation more than **1 hour** away: refuse.
- Any pollutant unit other than `ug/m3` or `µg/m³`: refuse, except CO `mg/m3` converted ×1,000.
- Any pollutant with averaging period other than declared `1h`: refuse.
- No 168 consecutive same-station previous hourly PM2.5 readings: refuse.
- Any future time information, missing or wrong feature name, duplicate/misordered lags: refuse.
- Original model's input feature order comes from its saved bundle, not a manually guessed ordering.

**Note:** User-provided station name/provider are not cryptographically authenticated by the endpoint. Automated provider verification is future work; do not use the results for regulatory action without confirming the actual provenance.

## Measurement units expected in the original training columns

| Variable | Unit |
| --- | --- |
| PM2.5, PM10, CO, NO₂, SO₂, O₃, Dust | µg/m³ |
| Temperature | °C |
| Humidity | % |
| Wind speed | km/h |
| Wind direction | degrees |
| Precipitation | mm |
| Mean sea-level pressure | hPa |

Unit conversions do not fix incompatible time averaging or sensor calibration.

## Remaining work, ranked by deadline priority

**Must-have:** rerun evaluation on your local final CSV, verify aligned metrics, review episodes and their evidence, complete a screenshot-ready Streamlit dashboard, update final report/presentation.

**Should-have:** verify OpenAQ provider/station information, fetch weather, and add the strict location endpoint after local checks.

**Could-have:** current CPCB auto-fetching, interactive maps, in-dashboard SHAP/K-Means, and individually validated missing-pollutant estimators. Do not let these jeopardize the 3 December submission.

## External source documentation

- Open-Meteo weather: https://open-meteo.com/en/docs
- OpenAQ v3 stations: https://docs.openaq.org/api/operations/locations_get_v3_locations_get
- CPCB-linked data.gov.in dataset: https://data.gov.in/resource/real-time-air-quality-index-various-locations

**Accuracy is not guaranteed for new live inputs.** The historically reported results must be re-evaluated on aligned real observations before new deployment claims.
