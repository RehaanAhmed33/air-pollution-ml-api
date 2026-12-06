# V6 Dashboard upgrade — global overview, map, station directory and trends

**What changed:** This update adds useful dashboard capabilities on top of the tested MySQL V5 project. No ML model retraining, no new login system, no new MySQL schema, no repeat migration.

## New or improved features

1. **Global archive overview** — current MySQL counts for snapshots, stations, pollutant rows, state groups, city/state groups, geocoded stations and research notes.
2. **City and locality search** — preserves the India city/locality/coordinate search on the main prediction page; the new station directory also supports state, city and free-text station searches.
3. **Interactive monitoring-station map** — plots only saved valid station coordinates; hover shows station/city and archived row counts; selectable filters. Map tiles require internet.
4. **Seven pollutant cards** — existing PM2.5, PM10, CO, NO₂, SO₂, O₃ and dust cards preserved.
5. **Interactive hourly/daily trend graph** — select any of the seven pollutant series; hourly history or mean of available modelled hours by local day. Existing PM2.5 increase/decrease chart retained. Daily averages may include incomplete days.
6. **Station directory** — searchable/filterable MySQL station table, map, CSV export, station-level archived pollutant details.
7. **Data freshness and timestamps** — show latest available source timestamp, CSV import timestamp (UTC), provider current hour (IST) and actual API retrieval timestamp (UTC, cached up to 15 min).
8. **Source indicators** — MySQL CPCB/OGD archive vs Open-Meteo/CAMS modelled input vs own XGBoost prediction vs historical evaluation.

## What has NOT changed

- Our deployed XGBoost/FastAPI request schema and trained model are unchanged.
- MySQL data and CRUD research notes are unchanged. **Do not run `migrate_sqlite_to_mysql.py` again** on a populated MySQL database.
- Research evaluation pages and SHAP/anomaly project work are retained.
- No role-based access or authentication system has been added.

## Setup for someone already using V5

1. Extract `Air_Pollution_MySQL_v6.zip` — do **not** copy it on top of the old folder; the project files should be together in `Air_Pollution_MySQL_v6`.
2. Start **MySQL Server**. Reuse your existing populated `air_pollution_monitoring` database.
3. Open Command Prompt/Anaconda Prompt and `cd` to the extracted **inner project folder** containing `simple_location_dashboard.py`.
4. Install the package dependencies if needed:

   ```bat
   python -m pip install -r requirements_dashboard.txt
   ```

5. In that **same** Command Prompt set the settings locally (substitute your own username/password; never paste real passwords into chat):

   ```bat
   set "MYSQL_HOST=127.0.0.1"
   set "MYSQL_PORT=3306"
   set "MYSQL_DATABASE=air_pollution_monitoring"
   set "MYSQL_USER=root"
   set "MYSQL_PASSWORD=YOUR_PRIVATE_MYSQL_PASSWORD"
   ```

6. Verify and start:

   ```bat
   python check_mysql.py
   python -m streamlit run simple_location_dashboard.py
   ```

7. Open `http://localhost:8501`. Click **Global Overview & Station Map** in Streamlit's sidebar, or use the link above the main location search. The original **MySQL Monitoring** and **Station Notes CRUD** pages remain in the sidebar.

## Demo order

1. Main page: MySQL archive counts then Hyderabad city search → own XGBoost next-hour forecast → seven modelled pollutant cards → PM2.5 change graph → choose PM10 or PM2.5 daily trend.
2. Global Overview page: show government snapshot provenance, archive time and import time → filter Telangana/Hyderabad → interact with map pins → station details and search.
3. MySQL Monitoring page: show raw archived pollutant records (never claim verified unit conversion).
4. Station Notes CRUD: create/read/update/delete a test note.
5. Historical research pages: show comparison and anomaly analysis if supporting saved result files are present.

## Limits

- Imported CPCB/OGD CSV is a **snapshot**, not live sensor history. Source timestamp timezone, raw units and averaging periods were not independently verified. Do not represent one snapshot as historical hourly trends.
- Hourly/daily pollution graphs use **Open-Meteo/CAMS modelled** data. The daily figure is the mean of available modelled hourly values, not an official 24-hour measured AQI.
- Historical XGBoost test accuracy has not been established for real-world operational forecasting with modelled or imputed inputs.
- The MySQL Server must be running; the overview and map fail gracefully when not available. The forecast page can still run if its independent data/ML service is available.
- Database CRUD interface is designed for local demonstration, not publicly accessible production use.
- Real MySQL integration needs to be verified on your Windows computer; automated tests here use mocks and the bundled legacy dataset.
