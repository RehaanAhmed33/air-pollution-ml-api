# Final V5.1 Government-Only Verification — Group G1802

Mark each item only after checking the demonstration laptop.

## Launch and database
- [ ] MySQL service is running; `python check_mysql.py` succeeds.
- [ ] The populated archive has **1 snapshot, 570 stations and 3,990 archived pollutant records**.
- [ ] `python web_server.py` starts and `http://127.0.0.1:8000` opens with MySQL connected.
- [ ] No other server is using port 8000.

## Unified search and geographical validation
- [ ] Search `hyd` in the header and select the Hyderabad city reference or a named Hyderabad station.
- [ ] Only one universal city/station search is shown; Air Quality still offers optional coordinate entry.
- [ ] Selecting a station updates the name AND coordinates on Government Overview, Air Quality and Forecast.
- [ ] Enter **latitude 0, longitude 0** in Air Quality and click **Use coordinates**. Expect a visible rejection, **not new pollutant readings**.
- [ ] Repeat `(0,0)` on PM2.5 Forecast: no XGBoost result is generated.
- [ ] A valid Hyderabad coordinate such as 17.385, 78.4867 can load modelled data.
- [ ] Try a location within the operating window but farther than 50 km from the original 28 training sites: model must refuse the next-hour forecast.

## Monitoring and analytical workflows
- [ ] Hyderabad map has its actual 14 archived stations; choose one marker and inspect coordinates.
- [ ] Try Delhi / Mumbai and verify the correct city's station list, labels and coordinates.
- [ ] Map tiles load with no CARTO API-key overlay.
- [ ] Select an archived station; raw pollutant rows and matching available source dates appear; CSV export works.
- [ ] Government Overview shows seven pollutant types, hourly changes and weather labelled **modelled**.
- [ ] Possible-source indicators are explicitly **not confirmed causes**.
- [ ] PM2.5 Forecast loads the bundled local XGBoost Joblib model and reports next-hour result, target time, context and imputed-input warnings.
- [ ] Area Comparison, Anomalies, Model Evaluation & SHAP and System Status open with coherent source labels.
- [ ] Create, view, edit and delete one temporary Government Investigation Note; do not edit government source rows.

## Submission and accuracy
- [ ] Only the Government stakeholder appears.
- [ ] PPT and report identify Air Pollution Intelligence, G1802, the four team members and mentor Arti Bhudhiraja.
- [ ] Required certificate/reviewer dates and signatures are completed.
- [ ] State the distinction: CPCB/OGD **archived snapshot** vs Open-Meteo/CAMS **modelled concentrations** vs XGBoost **experimental prediction**.
- [ ] Historical test R² is NOT presented as verified live forecasting performance.
- [ ] Save a local backup and rehearse one successful end-to-end demo.

## Expected automated regression checks
In Anaconda Prompt from the project folder:

```bat
python -m pytest -q tests tests_alert tests_live tests_simple tests_xgboost tests_mysql tests_web tests_government
```

Offline automated tests reported **140 passed** for this V5.1 build (2 model-deserialization warnings). Live API, internet map tiles, and the user's MySQL Server still require laptop verification.
