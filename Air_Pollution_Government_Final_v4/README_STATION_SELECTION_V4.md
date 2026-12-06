# Government Final V4 — selectable monitoring-station locations

This is a Government-only dashboard using the existing MySQL monitoring archive and **the existing trained XGBoost PM2.5 model**. No database migration or model retraining is required.

## Main change

The monitoring-station map now treats every archived geocoded station as a *selectable location*, not just a decorative marker. It works for any city in the MySQL directory, not only Hyderabad.

- **City selector:** Lists cities with archived station coordinates and the number of stations in each. If the current searched city has matching stations, the map starts filtered to that city.
- **Pollutant and station-name filters:** Narrow the map markers and directory using MySQL station metadata and existing archive pollutant availability.
- **Select a turquoise map marker or directory row:** Shows its exact stored coordinates, recorded raw pollutant means, latest archive timestamps and source warnings.
- **Forecast PM2.5 here:** Saves the selected station's coordinates, opens the XGBoost forecast page and runs the genuine local-model forecast if the 50 km historical-site rule allows it.
- **Modelled pollutant data here:** Opens the environmental modelled data for the selected coordinates.
- **Archived records:** Opens the matching station in the MySQL archive.
- **PM2.5 Forecast page station selector:** Allows changing to any named station directly using city + station dropdowns, without going back to the map.

As checked in the bundled archived station backup, the directory has **14 stations with city Hyderabad**, **57 in Delhi**, and **25 in Mumbai**. It contains **570 stations overall**. The number of selectable points depends on actual data, not a hardcoded 15-per-city assumption.

## Important scientific distinction

**Archived station coordinates are real named monitoring-station locations.** But the archived CSV is only a snapshot with unverified units and averaging periods. The **new next-hour XGBoost forecast uses Open-Meteo/CAMS modelled and sometimes imputed inputs for the chosen coordinates**, not the station's archived snapshot readings or a live sensor feed. Stations near each other may share a modelled environmental grid cell, so distinct coordinates do not guarantee distinct numerical forecasts. A forecast is unavailable at a point farther than 50 km from the nearest original training site, or if external data/models are unavailable. No number is fabricated in those cases.

## Windows run commands (on existing MySQL computer)

Extract this V4 ZIP into a NEW folder. Do not merge with V2 or V3. In Anaconda Prompt:

```bat
cd /d "C:\Users\TECH-GENIUSES\Air_Pollution_Government_Final_v4"
set "MYSQL_HOST=127.0.0.1"
set "MYSQL_PORT=3306"
set "MYSQL_DATABASE=air_pollution_monitoring"
set "MYSQL_USER=root"
set "MYSQL_PASSWORD=YOUR_PRIVATE_MYSQL_PASSWORD"
python -m pip install -r requirements_web.txt
python check_mysql.py
python web_server.py
```

Set your own MySQL password privately in the same terminal. Open **http://127.0.0.1:8000** and press **Ctrl + Shift + R** once to clear old cached assets. Stop the earlier local web server first by pressing **Ctrl + C** in its Anaconda Prompt window. Do not migrate your existing populated database again.

## Demo flow

1. Search **Hyderabad**, open **Monitoring Station Map**, and confirm **14** stations can be filtered.
2. Select **Somajiguda**: verify the saved coordinates **17.417094, 78.457437**, source timestamp and archived values.
3. Click **Forecast PM2.5 here**: the system opens the forecast view, uses these coordinates and attempts local XGBoost inference. It may require working internet/modelled provider access.
4. Return to the map and choose **Sanathnagar** or **Kokapet**, then repeat. Compare the *locations*, noting model-grid overlap may produce similar forecasts.
5. Choose **Delhi** and verify the city dropdown lists 57 sites (assuming the same project snapshot). Repeat selection with a station.
6. If Delhi is outside the 50 km coverage rule for a selected location, the application must display **forecast unavailable** instead of inventing a value. The archived readings and modelled Air Quality page remain available.
7. Test database investigation notes and model historical evaluation.

## Automated verification

The project contains pure JavaScript station filtering and location-selection tests, Python checks grounded against the bundled archived station backup, and all prior API/ML/database test modules. These tests do not replace on-computer visual map and live environmental-provider tests.
