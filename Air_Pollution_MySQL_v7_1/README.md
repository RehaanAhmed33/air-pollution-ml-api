# Air Pollution Intelligence — V7.1 Web Dashboard

**Current primary interface:** `web_server.py` (HTML/CSS/JavaScript + Starlette). The older Streamlit dashboard remains available, but V7.1's three stakeholder views are in the web app.

**Start here:** `README_WEB_FRONTEND.md` for Windows setup, MySQL connection, location map and researcher-view options.

## Corrected assessment rules in V7.1

- **Government:** Seven current *modelled* pollutants, 14 fixed priority metro areas, archive station selector and possible source indicators. One-hour pollutant values receive **no official CPCB AQI category**; screening rules are explicitly exploratory, not causal proof.
- **Citizen:** Any selected India map point can be checked. CPCB **PM2.5 24-hour concentration category** is shown only with 24 complete consecutive modelled hourly readings. The separate **experimental XGBoost next-hour forecast** is available only within 50 km of a training site. An hourly forecast is never used as a 24h category or called an official AQI.
- **Researcher:** All seven pollutants can be analyzed; only PM2.5 has our XGBoost trained model. An optional shared code can gate the web view, but this is not identity-based authentication.

MySQL is unchanged. **Do not run the migration script again** if your existing database already has 570 stations and 3,990 archived pollutant rows. The local ML code has not been retrained.

## Run (Windows, from extracted project folder)

```bat
python -m pip install -r requirements_web.txt
python web_server.py
```

Open http://127.0.0.1:8000. Test offline Python+web routes via `python -m pytest tests_web -q` (pytest optional: `python -m pip install pytest`). Tests do not verify your MySQL, network provider or deployed model in real time.

References: https://airquality.cpcb.gov.in/ccr_docs/About_AQI.pdf and https://open-meteo.com/en/docs/air-quality-api
