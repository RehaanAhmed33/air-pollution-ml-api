# Windows / Anaconda Prompt — exact commands

## 1. Extract and open the project folder

Extract `Air_Pollution_Government_Final.zip`. In File Explorer, open the **inner folder that contains** `web_server.py`, `web_api.py`, `requirements_web.txt` and `check_mysql.py`.

Click File Explorer's address bar, type `cmd`, and press Enter — this opens a command prompt at the correct folder. Or use Anaconda Prompt and:

```bat
cd /d "PATH_COPIED_FROM_EXPLORER"
dir
```

## 2. Start MySQL Server and configure credentials

Ensure MySQL80 (or your MySQL service) is running in `services.msc`. **Only in the same prompt in which you will start the Python server**, enter:

```bat
set "MYSQL_HOST=127.0.0.1"
set "MYSQL_PORT=3306"
set "MYSQL_DATABASE=air_pollution_monitoring"
set "MYSQL_USER=root"
set "MYSQL_PASSWORD=YOUR_PRIVATE_PASSWORD"
```

Replace the placeholder with your own MySQL password. **Do not send or paste your real password into ChatGPT/screenshots.**

If your MySQL database already has the 570 stations, 3,990 readings and 1 snapshot, **do not run `migrate_sqlite_to_mysql.py` again**.

## 3. Install project dependencies

```bat
python -m pip install -r requirements_web.txt
```

This installs the government web app, MySQL connector and data-processing dependencies; it does not retrain models. On systems that already have them, pip reports "Requirement already satisfied". A warning about outdated `bottleneck` does not prevent web-server startup.

## 4. Check MySQL and start the site

```bat
python check_mysql.py
python web_server.py
```

Expected MySQL counts from your existing database:

```text
MySQL connection: OK
snapshots: 1
stations: 570
readings: 3990
research_notes: 0   (or more if notes were added)
```

Open <http://127.0.0.1:8000>. **Keep the command window open.**

If port 8000 is already occupied, either close the previous server or choose another port in the same window:

```bat
set "PORT=8001"
python web_server.py
```

Then browse to <http://127.0.0.1:8001>. The old server's PID printed in an earlier error is *not* necessarily the process currently occupying the port.

## 5. Demo sequence

Go to **Government Overview**, select **Hyderabad** in the fixed priority list and click **Inspect area**. On **Air Quality & Sources**, show modelled pollutant cards, hourly graph and possible-source hints. Next inspect **Monitoring Station Map**, **Archived Station Records**, **Area Comparison**, **PM2.5 AI Forecast**, **Anomaly Investigations**, **Model Evaluation & SHAP**, and **Government Investigation Notes** (CRUD).

- The Government archive and notes require local MySQL.
- Open-Meteo air quality/weather and the map tiles require internet.
- XGBoost inference defaults to the existing remote project API, so it may need internet and can fail if the external service is down. It returns unavailable rather than fabricated predictions.
- All web pages are available in the same FastAPI app, **not** from Streamlit. `simple_location_dashboard.py` is preserved for historical reference, not required to launch the final website.

## Optional: compatible local XGBoost inference

The trained bundle is packaged at `ml_artifacts/xgboost_advanced.joblib`. To try local inference (rather than the remote API), install optional ML dependencies and copy the model into the main project folder:

```bat
python -m pip install -r requirements_local_model.txt
copy "ml_artifacts\xgboost_advanced.joblib" ".\xgboost_advanced.joblib"
```

Model pickles depend on compatible Python and library versions; if the locally loaded model gives a compatibility error, delete only the copied root `xgboost_advanced.joblib` and return to the remote API. Keep the archive copy. **Do not use or load untrusted model files.** The test results reported in our project were evaluated historically, not on live modelled inputs.

## If the website won't open

1. Run `python check_mysql.py` and confirm the MySQL service/credentials.
2. Start `python web_server.py`; wait for `Uvicorn running on http://127.0.0.1:8000` with **no port-binding error**.
3. Enter that exact local address in the browser, not `localhost:8501`.
4. For a missing dependency: rerun `python -m pip install -r requirements_web.txt`.
5. For browser map tiles: check internet/CDN access. Station-list and data workflows remain available without map tiles.
6. For unavailable predictions: first verify you're within 50 km of a historical training site, then check Open-Meteo and the XGBoost API.
