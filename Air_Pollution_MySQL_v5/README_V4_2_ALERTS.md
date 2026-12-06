> **MySQL V5 note:** These are earlier feature instructions. The active database and startup instructions are in [`README_MYSQL.md`](README_MYSQL.md).

# Version 4.2 — Next-hour PM2.5 increase and unusual-level alerts

This is an extension of the working Version 4.1, not a replacement for the trained XGBoost model. It adds a simple explanation directly under **Our XGBoost — next-hour PM2.5 prediction**.

## What is new

After the experimental XGBoost prediction, the dashboard compares it with the **past 169 modelled hourly PM2.5 inputs** (the 168 lag hours plus the current hour). It shows:

- **Possible unusual PM2.5 increase:** next-hour prediction rises materially and exceeds the recent upper reference.
- **Higher than recent usual, but decreasing:** forecast is still unusually elevated compared with the preceding week but is falling.
- **PM2.5 expected to increase / decrease:** predicted movement is notable, without flagging a higher-than-usual level.
- **No unusual increase detected:** forecast does not pass this project's relative thresholds.

The reference is the preceding modelled hourly PM2.5 series; **it is not actual CPCB measurements**. The displayed typical concentration is its median, and the "higher than usual" reference is its 90th percentile. An unusually high flag requires exceeding both the 90th percentile and the median by at least max(5 µg/m³, 15% of the median). A notable increase/decrease is at least max(5 µg/m³, twice the median absolute hourly difference). These are heuristic comparison rules, not a validated environmental-anomaly classifier, official AQI limits or a health safety category.

It does **not** claim that a pollutant reading causes more pollution. Higher concentrations may indicate greater pollutant burden, but this application cannot diagnose a real-world incident or its causes from forecasts alone. Historical XGBoost test results and the external Open-Meteo comparison remain separate.

## Installation (simple)

Extract the complete ZIP alongside your earlier Version 4.1 folder. Do not delete the working previous version.

Open **Anaconda Prompt** and run:

```bat
cd /d "%USERPROFILE%\Air_Pollution_XGBoost_Alerts_v4_2"
python -m pip install -r requirements_dashboard.txt
python -m streamlit run simple_location_dashboard.py
```

Open `http://localhost:8501`, enter **Delhi** or **Hyderabad**, and click **Show pollution results**. The new **Next-hour PM2.5 alert** appears under the XGBoost result when the required input history exists.

If you want to update an existing working Version 4.1 folder rather than extract the complete ZIP, copy **all three** of these files from Version 4.2 (not just the dashboard):

- `simple_location_dashboard.py`
- `live_xgboost_service.py`
- `pm25_alerts.py`

The unchanged model file, local database, saved predictions, and historical reference can remain where they are. A local trained `xgboost_advanced.joblib` was not included in the package; the existing deployed XGBoost API is used if the local bundle is absent.

## Verification

```bat
python -m unittest discover -s tests_alert -v
```

All 70 available offline unit tests passed during development (including the 8 new alert tests). Live external input and location-specific model accuracy still need verification; this remains an experimental model-input workflow.
