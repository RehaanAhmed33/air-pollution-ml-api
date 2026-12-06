# CPCB current-readings integration for the air pollution ML project

This code **does not retrain or modify** the existing Random Forest, XGBoost, SHAP, K-Means or anomaly files.

## Setup (Windows / Jupyter or Anaconda Prompt)

1. Put `air_pollution_cpcb_app.py` and `cpcb_client.py` in the **same folder**.
2. Install: `pip install -r requirements_cpcb.txt` (or in Jupyter: `%pip install streamlit pandas numpy requests`).
3. At https://www.data.gov.in/ sign in and obtain your own API key (Help: https://www.data.gov.in/help).
4. Run: `streamlit run air_pollution_cpcb_app.py` from that folder. In a Jupyter cell, use `!streamlit run air_pollution_cpcb_app.py` instead.
5. Enter your API key in the app, choose a city (e.g. `Hyderabad`), and click **Fetch latest official CPCB reports**.
6. Select a station and review its source timestamps and pollutant values. The app will append deduplicated snapshots to `cpcb_live_snapshots.csv` in your results folder whenever you click Fetch.
7. Use **Historical Backtesting** for the previously saved RF/XGBoost 2025 test forecasts and anomaly flags.

### File location

By default your existing results are read from:
`C:\Users\TECH-GENIUSES\final_project_results`

Alternatively set environment variable `AIR_PROJECT_RESULTS` to a different folder.

You may set `DATA_GOV_IN_API_KEY` as an environment variable rather than typing the API key into Streamlit. Keep this key private; never commit it to GitHub or paste it into chats.

### Scientific limitations

- The CPCB-backed data.gov.in endpoint exposes recent per-station **pollutant summaries** (e.g. `pollutant_avg`), not guaranteed raw measurements for arbitrary hourly windows. The source update timestamp may be old. Treat source-supplied units as authoritative.
- The local six-hour chart is built only from distinct updates actually collected **after enabling this app**. Until enough different updates arrive, it cannot show six genuine reporting hours. The data may represent averaging periods, not instantaneous concentration.
- The trained 2025 models require exact verified preprocessing and up to 168 hours of lagged input. This app **does not claim to make live predictions** from the CPCB summary endpoint; it only shows saved historical forecasts alongside a separate current-data view.
- A government station may not be one of the 28 sites in the existing dataset. Do not silently match stations or assume the current CPCB schema is compatible with historical training units.
- API connectivity and the actual freshness of any current station were not tested against an authenticated key here. The app displays live API errors without inventing data.

Data source: https://www.data.gov.in/resource/real-time-air-quality-index-various-locations


### Troubleshooting: Could not reach the data.gov.in API

The error means the HTTP request failed **before receiving a valid response**.
It does not, on its own, mean your API key is incorrect. The updated client
distinguishes DNS, connection timeout, server timeout, proxy and SSL errors.

In Anaconda Prompt in the project folder, run:

```bat
nslookup api.data.gov.in
```

Then run this independent **connection test without an API key** (403 or 401
means the server was reached and rejected the unauthenticated request; it is
not a successful data fetch):

```bat
python -c "import requests; u='https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69'; r=requests.get(u,params={'format':'json','limit':1},timeout=20); print('HTTP:',r.status_code); print('Response sample:',r.text[:160])"
```

If DNS fails, examine local connection/DNS. If the HTTPS test fails, check
network/firewall, date/time, proxy or service outages. If it returns HTTP 401
or 403, the network connection works; verify your API key in the app. Never
share your API key publicly. The CPCB tab retrieves recent summaries only;
it does not yet generate a new ML forecast using live data.
