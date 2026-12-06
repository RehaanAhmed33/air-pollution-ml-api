# Government Air Pollution Intelligence — v3 (precise location selection)

## What changed (6 December 2026)
- **Search suggestions while typing**: Type `hyd` in the top search box. The dashboard offers the **Hyderabad city reference point** plus matching locations from the **570 archived government stations** (when MySQL is connected). Hyderabad's existing archive includes Somajiguda, Sanathnagar, Kokapet, Bollaram, New Malakpet, Nacharam, etc.
- **Search results identify their source**: City reference point / Government station coordinate / Geocoded place. The search doesn't silently select a city when multiple options exist.
- **Pick a precise coordinate**: Open **PM2.5 AI Forecast** and use the clickable, draggable OpenStreetMap pin. Click **Use selected map point** to apply the selected coordinates across pages, then run the one-hour XGBoost forecast.
- **Precise labels**: All displayed location/forecast values show the selected coordinates. A city reference coordinate is *not* an independently certified geographic centre and does not summarize an entire city's air quality. Archived station coordinates are not live station pollutant readings.
- Existing local saved XGBoost PM2.5 model, 32 features, 50 km coverage gate, MySQL tables and CRUD remain unchanged.

## How to run on Windows
Stop the old server with Ctrl+C in its Anaconda Prompt. Extract the v3 ZIP in `C:\\Users\\TECH-GENIUSES\\` and open Anaconda Prompt:

```bat
cd /d "C:\\Users\\TECH-GENIUSES\\Air_Pollution_Government_Final_v3"
set "MYSQL_HOST=127.0.0.1"
set "MYSQL_PORT=3306"
set "MYSQL_DATABASE=air_pollution_monitoring"
set "MYSQL_USER=root"
set "MYSQL_PASSWORD=YOUR_PRIVATE_PASSWORD"
python -m pip install -r requirements_web.txt
python check_mysql.py
python web_server.py
```
Then open http://127.0.0.1:8000 and press Ctrl+Shift+R. Use your own MySQL password privately; do not post it in chats.

### To test Hyderabad
1. Type `hyd` into the top search (do not press Enter yet). Choose **Somajiguda**, **Sanathnagar**, **Kokapet**, or another available **archived station**; note its coordinates. These stations are selectable reference points, not proven neighborhood centrepoints.
2. Or choose **Hyderabad city reference** to examine the original city-level geocoding point (a single coordinate, not a citywide average).
3. Select **PM2.5 AI Forecast**. The map displays the selected coordinate; clicking a different spot moves the marker. Use **Use selected map point** and then run forecasting.
4. Check the result displays the actual latitude/longitude used for XGBoost inference, and that it is labelled **experimental using modelled Open-Meteo/CAMS input**.

## Limits
- This is a location-selective research prototype. The 50 km nearest-training-site rule is preserved. Outside that region the XGBoost forecast is refused; current modelled pollutants can still be inspected.
- Open-Meteo/CAMS concentrations are **modelled on a spatial grid**, so a precise map pin does **not** mean meter-scale accuracy or a sensor at the clicked spot.
- Instant suggestions are based on the local curated priority list and MySQL station coordinates. An optional explicit Enter search uses Open-Meteo's place geocoder; it may not know every named neighborhood. For an unlisted locality, choose it on the map.
- OpenStreetMap tiles/Leaflet library and external air-quality API require internet. Tiles can fail if the internet is unavailable; manual latitude/longitude selection remains possible.
- Do **not** run the SQLite-to-MySQL migration again if the local database already has 570 stations and 3,990 pollutant records.
- Keep archived government readings, modelled pollutant concentrations, and XGBoost forecasts distinct. No new model was trained.
