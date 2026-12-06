> **MySQL V5 note:** These are earlier feature instructions. The active database and startup instructions are in [`README_MYSQL.md`](README_MYSQL.md).

**V4.1 NOTE:** Main screen order is: experimental XGBoost prediction → modelled pollutant values → PM2.5 change graph. Historical XGBoost predictions and external Open-Meteo forecasts are optional expandable sections. See README_START_HERE.md for current instructions.

# Simplified location dashboard — installation and interpretation

The earlier project had multiple tabs and station selectors. This add-on gives you one easy screen:

1. Enter an **Indian city/area** (or use latitude/longitude).
2. Select the correct matching location, if necessary.
3. View **PM2.5, PM10, CO, NO₂, SO₂, O₃ and dust**, in µg/m³, obtained from Open-Meteo's modelled air-quality output.
4. See a **one-hour-ahead PM2.5 estimate from Open-Meteo/CAMS** (not from the trained XGBoost model).
5. See an hourly **increase/decrease bar graph** with optional flags for unusually large changes. These flags are a statistical visualization, not verified incidents.
6. Optionally inspect the closest saved government CSV station (raw snapshot only, unit/averaging unknown) from the existing SQLite database.

**Important:** The trained historical Random Forest/XGBoost models have not been changed. Live XGBoost inference still requires a compatible station data source and 168 real historical hourly PM2.5 readings. The CPCB snapshot does not provide these. The Open-Meteo next-hour forecast is an external provider's modelled estimate, **not a prediction by our trained XGBoost**. If an API call fails or there is no next-hour value, the app does not invent one.

## Windows / Anaconda installation

- Keep your existing V3.2 project, SQLite database, database page, and Anomaly Review add-on. **Do not delete them.**
- Extract `Simple_Location_Dashboard_Addon.zip`.
- Copy **both** `simple_location_dashboard.py` and `simple_location_service.py` into the **top-level directory** of your existing `Air_Pollution_Project_Implementation_v3_2` folder, beside `air_quality_v3_dashboard.py`.
- You can also copy the `tests_simple` folder there if desired.

Then in Anaconda Prompt run:

```bat
cd /d "%USERPROFILE%\Air_Pollution_Project_Implementation_v3_2"
python -m pip install -r requirements_dashboard.txt
python -m streamlit run simple_location_dashboard.py
```

Open `http://localhost:8501`.

The user interface now has one location-based workflow. For example, type **Delhi**, click **Find pollution data**, select the intended place (when multiple options appear), then click **Show this location**.

The existing research dashboard is still available if you launch it instead:

```bat
python -m streamlit run air_quality_v3_dashboard.py
```

## Tests

```bat
python -m unittest discover -s tests_simple -v
```

## Source information and limitations

- Location search: Open-Meteo geocoding API. It can return more than one place; users choose the right result.
- Current pollutant estimates and next-hour PM2.5 forecast: Open-Meteo air-quality API, modelled forecasts, **not CPCB measurements**.
- Plot: consecutive hourly modelled PM2.5 estimates, differenced against the preceding hour. Bars above 0 = increases; below 0 = decreases. Unusually large changes are detected using a simple exploratory rule if enough consecutive hours are present; no causal or sensor-fault claim is supported.
- Optional SQLite: last saved government-published CSV snapshot, raw numbers without verified pollutant units or averaging periods. Data may be stale. It does not feed the forecast.
- The historical anomaly analysis of 407 observations / 385 episodes refers ONLY to the project's historical evaluated locations. It cannot be transferred automatically to a new city. The simple graph uses a different source and is not the same anomaly algorithm.
- No automatic live model predictions from the saved XGBoost bundle are claimed by this feature.

Open-Meteo documentation: https://open-meteo.com/en/docs/geocoding-api and https://open-meteo.com/en/docs/air-quality-api
