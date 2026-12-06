# Air Pollution Intelligence Platform — V3: monitoring feeds

**This update does not retrain the models, does not change your current Render deployment, and cannot guarantee a live forecast.**

The new "Stations & weather" tab has:
- Existing training-site coverage and current Open-Meteo weather (unchanged).
- CPCB-sourced data.gov.in monitoring-station summaries (requires your own API key).
- Existing optional OpenAQ station discovery (requires OpenAQ API key).
- Optional Open-Meteo CAMS **modelled** air-quality estimates (no key). These are NOT monitoring measurements.

## Run on Windows (Anaconda Prompt)

1. Extract `Air_Pollution_Project_Implementation_v3.zip` to your user folder. This creates a separate `Air_Pollution_Project_Implementation_v3` folder. Your V2 files are untouched.
2. Open **Anaconda Prompt** and run:

```bat
cd /d "%USERPROFILE%\Air_Pollution_Project_Implementation_v3"
python -m pip install -r requirements_dashboard.txt
python -m streamlit run air_quality_v3_dashboard.py
```

3. Go to `http://localhost:8501`, then select **Stations & weather**.
4. Keep the Hyderabad coordinates `17.385, 78.4867` for the first test.
5. Click **Fetch modelled air-quality estimates (no API key)**. Modelled pollutant data, if available, will be shown with a modelled-source warning.

**To test actual CPCB-sourced summaries:**

1. Obtain a legitimate API key from the [Open Government Data Platform India](https://data.gov.in/resource/real-time-air-quality-index-various-locations). The API source is `3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69`.
2. In the **same Anaconda Prompt** in which you will launch the dashboard (not in this chat), set:

```bat
set "DATA_GOV_IN_API_KEY=PASTE_YOUR_KEY_HERE"
python -m streamlit run air_quality_v3_dashboard.py
```

3. Choose **Stations & weather** and click **Fetch CPCB-sourced monitoring station readings**.
4. If the OGD site times out, the dashboard shows an error. It will NOT silently use modelled values as measurements.
5. Do **not share your key** or include it in a screenshot. If asked to show errors, hide anything sensitive.

**To test existing optional OpenAQ station discovery**: set `OPENAQ_API_KEY` similarly, and use the existing OpenAQ buttons. OpenAQ may not list every Indian station.

## API integration (optional, local testing before Render)

The ZIP includes `api/main.py` and a **new** `api/pollution_sources.py`. To deploy, place your existing `xgboost_advanced.joblib` beside `api/main.py` and follow the deployment instructions in the earlier V2 README.

New routes:
- `GET /monitoring/cpcb?latitude=17.385&longitude=78.4867&radius_km=25` requires `DATA_GOV_IN_API_KEY` on the **server**.
- `GET /monitoring/modelled-air?latitude=17.385&longitude=78.4867` gives clearly labelled CAMS model estimates, no CPCB sensor readings.

**Do not replace the deployed Render service yet.** The next stage is to verify the new routes locally with your actual model and source credentials. The old `/predict` endpoint is retained.

## Non-negotiable scientific safeguards

- CPCB OGD entries often contain **pollutant_avg**; they are not confirmed 1-hour inputs. The period may differ from your training data.
- This feed is **not** a verified 168-hour PM2.5 history source.
- "Station listed in CPCB-sourced data" does not independently verify the exact operator or station ID.
- The original XGBoost model still needs 168 contiguous **measured**, preceding hourly PM2.5 values plus compatible current measurements, including dust. Do not use an AQI index in place of a concentration.
- Concentrations are converted to µg/m³ only where the conversion is valid. The CO mg/m³ → µg/m³ conversion is ×1000.
- When averaging periods, station identity or source definitions don't match training, do not feed the values to `/predict-location`.
- Open-Meteo CAMS gives **modelled estimates**; its "dust" definition may not match the original `Dust_ugm3` training column.
- No automatic imputation or live forecasting is enabled by this V3 data-source update.

## Offline testing

```bat
python -m unittest discover -s tests -v
```

This tests mock CPCB pagination, unit rejection/conversion, provider failures, secrets-in-error protection, missing history, leakage, feature order, and existing model API handling.

## If no API key is available

You still have a working **historical scientific ML dashboard**, plus an **optional modelled air-quality preview**. The station sensor integration must be labelled "not configured" rather than shown as real readings.

## Suggested next verification

After running V3, share a screenshot of the Stations & weather tab showing either the CPCB-sourced station values **or** the modelled air-quality preview. If the government API fails, send the error text (never your key).

Version: V3 / 26 November 2026
