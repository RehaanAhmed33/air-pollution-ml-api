# Government Dashboard — Final v2 bug fixes (4 December 2026)

## Fixes based on the reported screenshots

1. **Hyderabad/Delhi mismatch:** The Government Overview's curated priority-area dropdown now synchronizes with the *active global searched location*. Searching Hyderabad selects Hyderabad, not Delhi. Changing the curated area automatically refreshes the displayed location and modelled pollutant data. A genuinely custom locality is labelled as a custom searched location rather than silently showing a different priority city. The adjacent button opens the detailed Air Quality page.
2. **Archived station mismatch:** The Archived Station Records page now initially chooses a station from the selected searched city (when one exists), instead of beginning with the first unrelated city alphabetically. If the searched city is not represented, it displays a choose-station prompt instead of silently showing another city. Changing stations also updates available dates and pollutant filters to the actual MySQL snapshot coverage. For stations with only one source timestamp, raw observations are displayed rather than falsely portraying them as hourly/daily trends.
3. **Blank charts and wrong date presets:** Source date bounds are read from actual archived station/pollutant timestamps, not the present day. The old 1–3 December filter could not find the archived records from 26 November.
4. **Map tiles blocked by an API-key message:** The default basemap now uses standard OpenStreetMap tiles, *not* CARTO's API-key map service. Leaflet station pins and directory are supplied by your MySQL database. Internet is needed for tiles. If tiles fail, an explanatory message appears rather than implying all stations vanished. The map begins centered on the current searched area where local station coordinates exist; a Fit All Stations control restores the full-India view.
5. **Actual XGBoost PM2.5 forecast:** `live_xgboost_service.predict_xgboost()` now looks for the bundled model at `ml_artifacts/xgboost_advanced.joblib` *first*. Previously it skipped that location and called Render, which timed out. Install `requirements_web.txt` (includes `xgboost`, `joblib`, and compatible `scikit-learn`) then the actual local trained model is executed. The 50 km coverage rule and experimental forecast limitations remain.
6. **Seven pollutants on Government Overview:** Dust is now included alongside PM2.5, PM10, NO₂, SO₂, O₃ and CO. Card grid adapts to seven values.
7. **Cache/version handling:** Frontend assets have versioned URLs, and the sidebar identifies the updated version. Refresh with Ctrl+Shift+R after restarting the server.

## What was verified here

- Python syntax and browser JavaScript syntax checks.
- All existing automated tests, plus added regression tests.
- Local FastAPI health/priority/source endpoints.
- Actual saved XGBoost model can load locally and predict from an offline fixture with 32 correctly generated features (the fixture simulates external modelled API responses; it is **not** an independently verified live forecasting measurement).
- The pure JavaScript priority-location matcher matches Hyderabad, Delhi and custom locations correctly.
- An end-to-end real browser interaction test was attempted, but this execution environment blocks the browser from connecting to its own local server. **The complete UI interaction and real MySQL/Internet features need testing on the user's PC.**

## How to launch on the user's Windows computer

1. Extract `Air_Pollution_Government_Final_v2.zip` to a fresh folder. Locate `web_server.py`.
2. Stop the *old* running web server with **Ctrl+C** in the old Anaconda Prompt, otherwise opening port 8000 will still show the previous version or fail.
3. Open Anaconda Prompt in the extracted directory. Set MySQL settings in that same window (do not share your password).
4. Run `python -m pip install -r requirements_web.txt`, then `python check_mysql.py`, then `python web_server.py`.
5. Open `http://127.0.0.1:8000` and press **Ctrl+Shift+R** to bypass browser cache. Verify sidebar subtitle `Government monitoring & decision support · Final v2`.
6. On the overview page search Hyderabad. The priority-area dropdown and header should both say Hyderabad. On Archived Station Records the selected station should belong to Hyderabad, if present.
7. On the map check that background tiles display rather than CARTO API-key watermarks; click station pins. On PM2.5 AI Forecast choose Hyderabad and confirm `execution: local saved Joblib bundle` when the forecast API is available.

**No database migration is needed again.** Your current MySQL database with 570 stations and 3,990 readings is reused.

## Data-science limitations preserved

- Modelled CAMS/Open-Meteo inputs are **not** verified measurements from government sensors.
- CPCB/OGD snapshot values have unverified units/averaging periods; single snapshots are **not** a time-series.
- Priority cities are curated, not ranked by measured crowding.
- Possible source causes are hypothesis-level indicators, not proven causes.
- Historical test accuracy does not establish the experimental location forecast's live accuracy.
- No fabricated forecasts when models or inputs are unavailable.
