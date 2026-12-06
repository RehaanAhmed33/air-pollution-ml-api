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

**Government** lists 14 priority areas ranked by PM2.5 and, for any selected area or archived
MySQL station, shows seven pollutants with category bands, a 72-hour trend and the source types
that match the pollutant pattern (vehicles, industry, dust, burning, ozone, weak wind).
- "Priority areas" is a fixed list of large cities chosen by the team. It is not computed from population data.
- Source hints are rules on modelled values. They say where to look first and never confirm a cause.

**Citizen** shows a map of India. Click a point, search a place, type coordinates or share your location and get one answer: polluted or not polluted.
- Polluted means PM2.5 above 60 µg/m³.
- Within 50 km of a site the forecast model was tested on, the answer uses the next-hour forecast. Elsewhere it uses the current modelled level and says so.
- Points outside India are refused.

**Researcher** (optional access code) lets you choose a pollutant and a place.
- PM2.5 shows our XGBoost forecast beside the repeat-last-hour baseline and the provider forecast.
- Other pollutants have no trained model, so only the provider forecast and baseline appear. The page says this.
- Evidence tabs show the model comparison, the imputation check and the anomaly review.

## Limits you should state in the presentation
- All pollutant values are Open-Meteo/CAMS modelled values, not government sensor readings.
- The access code is a simple gate, not a full login system.
- Category bands follow CPCB breakpoints as the team understands them. Check them against the official table.
- The map uses Leaflet and OpenStreetMap tiles, and fonts come from Google Fonts, so the first load needs internet. Without it the map is replaced by search and coordinate boxes.
- Model comparison numbers are the ones reported in the project evaluation, typed into `web_service.py`.

## Tests
```bat
python -m pytest tests_web -q
```
These use fake providers and a real local HTTP server. They do not call Open-Meteo, MySQL or the Render model.
`tests_web/demo_server.py` runs the site on fake data for screenshots. Never use it for real results.
