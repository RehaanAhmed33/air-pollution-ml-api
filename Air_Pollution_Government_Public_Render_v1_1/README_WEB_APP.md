# AirSense India — Web Dashboard (HTML / CSS / JavaScript)

A new front end and FastAPI integration layer. The existing Streamlit app, `api/main.py`,
the ML services, the saved model and the MySQL schema are not modified.

Architecture: browser (`web/`) → FastAPI (`web_api.py`) → `web_data.py` → MySQL / existing services.
The browser never connects to MySQL directly.

## Run

1. Set the MySQL variables in the same terminal (see README_MYSQL.md).
2. Install the web dependencies:
   `python -m pip install -r requirements_web.txt`
3. Start the API and the dashboard from the project folder:
   `python -m uvicorn web_api:app --reload --port 8000`
4. Open http://127.0.0.1:8000

API documentation is at http://127.0.0.1:8000/docs.

## Environment variables

| Variable | Purpose | Default |
|---|---|---|
| MYSQL_HOST, MYSQL_PORT, MYSQL_DATABASE | Database location | 127.0.0.1, 3306, air_pollution_monitoring |
| MYSQL_USER, MYSQL_PASSWORD | Database credentials (required, never stored in files) | none |
| WEB_CORS_ORIGINS | Comma-separated allowed origins for other front ends | http://127.0.0.1:8000,http://localhost:8000 |
| XGBOOST_API_URL | Deployed XGBoost API used when no local model file exists | project default |
| AIR_PROJECT_RESULTS | Folder with saved test predictions, if stored elsewhere | none |

## Network

The map tiles, Leaflet, Chart.js, Lucide and Google Fonts load from CDNs, so the browser needs
internet access. Live pollution and weather data come from Open-Meteo.

## Data integrity

- Government archive values: units and averaging periods were not recorded at import, so they are labelled as such.
- Open-Meteo / CAMS values: labelled as modelled, not station measurements.
- Our XGBoost predictions: shown only when the existing pipeline produces them. If the model
  or its inputs are unavailable, the app states that no forecast was generated.
- Anomaly episodes: candidates for human review, not confirmed events.
- SHAP and K-Means: displayed only from saved outputs. None were found in this project, so
  the Explainable AI page reports them as not available.
