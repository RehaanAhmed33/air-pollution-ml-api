**V7.1 WEB UPDATE:** Civilian CPCB PM2.5 categories now use a complete 24-hour modelled mean; the one-hour XGBoost forecast is separate and restricted to locations within 50 km of a training site. Government single-hour values no longer claim CPCB categories. The researcher view is open unless you configure an optional shared code. Read `README_WEB_FRONTEND.md`.

# START HERE — Air Pollution Intelligence MySQL V6

**New: the front end is now plain HTML, CSS and JavaScript with Government, Citizen and Researcher views. Start with [README_WEB_FRONTEND.md](README_WEB_FRONTEND.md).** The Streamlit steps below still work.

**V6 adds a Global Overview & Station Map page, searchable station directory, timestamps, explicit sources and hourly/daily trends.** The existing XGBoost ML, MySQL schema/data and CRUD pages are retained.

Read [README_V6_DASHBOARD.md](README_V6_DASHBOARD.md) for step-by-step setup, and [README_MYSQL.md](README_MYSQL.md) for the original MySQL instructions.

1. Reuse the **existing** `air_pollution_monitoring` MySQL database (570 stations, 3,990 readings, 1 snapshot). **Do not re-run migration on a populated database.**
2. Set your private `MYSQL_*` environment variables in the same Command Prompt where you launch Streamlit.
3. `python -m pip install -r requirements_dashboard.txt` (only needed if dependencies are missing).
4. `python check_mysql.py`
5. `python -m streamlit run simple_location_dashboard.py`
6. Open `http://localhost:8501` and navigate to Global Overview & Station Map.

No retraining, model-file downloads, or app-account authentication are required for this upgrade.
