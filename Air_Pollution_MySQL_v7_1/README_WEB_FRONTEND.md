# Hawa web front end (HTML, CSS and JavaScript)

The Streamlit interface is replaced by a plain web front end in `web/`
(`index.html`, `css/styles.css`, `js/*.js`). A small Python server (`web_server.py`,
built on Starlette, the framework FastAPI is built on) serves it and exposes a JSON API.
The existing Streamlit files still work but are no longer needed.

## Run it

```bat
python -m pip install -r requirements_web.txt
python web_server.py
```
Open http://127.0.0.1:8000. On Windows you can double-click `RUN_WEB_DASHBOARD_WINDOWS.bat`.

Optional settings (set in the same Command Prompt before starting):

| Variable | Purpose |
|---|---|
| `RESEARCHER_ACCESS_CODE` | If set, the researcher view and its API need this code. If unset, the view is open. |
| `XGBOOST_API_URL` | Address of your deployed XGBoost API (defaults to the Render URL in the code). |
| `MYSQL_*` | Same MySQL settings as before; only the "Archived stations" list uses them. |
| `HOST`, `PORT` | Server address. Default 127.0.0.1:8000. |

## The three views

**Government** lists 14 fixed, team-selected priority areas ranked by **current modelled PM2.5**, and also searches archived MySQL stations. It shows seven current **modelled** pollutants, recent trends, and possible-source screening indicators. It does **not** assign official CPCB AQI categories to instantaneous values. Screening thresholds in `stakeholder_logic.py` are declared project heuristics, not environmental standards or confirmed causes. Ozone photochemistry requires both high O₃ and observed/modelled solar radiation.

**Citizen** has a clickable India map, place search, coordinates and location-sharing fallback. A CPCB PM2.5 concentration **category** is displayed only when there are **24 valid, consecutive, modelled hourly PM2.5 values** ending at the current provider hour; otherwise the category is unavailable. This uses CPCB's PM2.5 24-hour concentration breakpoints but is **not** an official multi-pollutant AQI or measured station data. The screening label above 60 µg/m³ refers only to the 24h mean, not the one-hour prediction.
- A **separate** optional one-hour XGBoost forecast is displayed only within 50 km of a training location. Outside that boundary the forecast is unavailable, while the last-24h category remains available if the history is complete.
- The forecast never determines the 24-hour PM2.5 category.

**Researcher** (optional shared access code) permits pollutant-specific history, repeat-last-hour baseline and external-provider next-hour comparison for all seven pollutants. Only PM2.5 has an XGBoost model. No official CPCB category is assigned to one-hour researcher values. If `RESEARCHER_ACCESS_CODE` is unset, the researcher view is open to anyone. If set, it is a shared demo code, **not** secure individual authentication or authorization; do not publicly deploy without proper access controls and HTTPS.

## Limits to explain
- All live environmental values are Open-Meteo/CAMS **modelled** estimates, not CPCB measured station observations.
- PM2.5 categories are CPCB **24-hour concentration breakpoints**, not AQI numbers. They require 24 consecutive modelled hours here, and incomplete history is clearly labelled unavailable.
- The next-hour XGBoost forecast is **experimental** and cannot be validated from this provider's own forecast alone.
- Map tiles and fonts require internet; coordinate entry remains available if the map fails.
- Existing historical model metrics are reported saved evaluation results, not live measured accuracy.

CPCB methodology reference: https://airquality.cpcb.gov.in/ccr_docs/About_AQI.pdf

## Tests
```bat
python -m pytest tests_web -q
```
These use fake providers and a real local HTTP server. They do not call Open-Meteo, MySQL or the Render model.
`tests_web/demo_server.py` runs the site on fake data for screenshots. Never use it for real results.
