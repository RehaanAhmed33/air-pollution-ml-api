# Air Pollution Intelligence — MySQL V6 Dashboard Edition

**Launch:** `python -m streamlit run simple_location_dashboard.py` from this directory after configuring local MySQL credentials.

V6 retains the trained XGBoost / FastAPI inference flow, archived government monitoring data in MySQL, research notes CRUD, and historical research pages. The new **Global Overview & Station Map** page adds station statistics, map, searchable directory, archive freshness and provenance. The main location page now also displays seven selectable modelled pollutant trends at hourly or daily aggregation.

See **`README_START_HERE.md`** and **`README_V6_DASHBOARD.md`**. Users with an already-populated MySQL database **do not need to re-run migration**.

*Government CSV = archived publication, Open-Meteo/CAMS = modelled concentrations, XGBoost = experimental prediction. No new app authentication was added.*
