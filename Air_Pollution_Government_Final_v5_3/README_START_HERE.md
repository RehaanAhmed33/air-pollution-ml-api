**V5.3:** Archived Station Records no longer asks for a From/To date, because the government MySQL archive contains a limited snapshot. Selecting a station and one pollutant now automatically displays all its available archived readings, alongside the separately labelled Open-Meteo/CAMS modelled hourly trend. The `Update` button and CSV export still work.

**V5.3 update:** The Government Overview includes possible-source indicators; the separate Air Quality page is removed. Archived Station Records now selects exactly one pollutant and shows **recent hourly modelled trend (Open-Meteo/CAMS)** separately from the **single archived CPCB snapshot reading**. Read `README_CHANGES_V5_2.md`.

# START HERE — Air Pollution Intelligence | Government Final V5.3

**Stakeholder:** Government environmental monitoring authorities only. **Project group G1802.**

V5.1/V5.3 rejects invalid Indian-operation-area coordinates (including 0,0) in the browser and API. See `README_COORDINATE_VALIDATION_V5_1.md`.

What's new: the header is the one universal city/station location search. Type `hyd`, choose a named archived station (14 Hyderabad stations) or city reference. Pressing Enter will list matching *local archive stations first*, and use external geocoding only when no archive/city match exists. Use the station-map city/name/pollutant filters for all 570 archived stations; the PM2.5 forecast page has its own station selectors.

**Run:** Start the MySQL Server; set your own `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` privately in Anaconda Prompt; then in this inner folder run:

```bat
python -m pip install -r requirements_web.txt
python check_mysql.py
python web_server.py
```

Open <http://127.0.0.1:8000> and press **Ctrl + Shift + R** if a previous version is cached.

- `README_UNIFIED_SEARCH_V5.md` — changes and use of unified search.
- `FINAL_QA_CHECKLIST_V5.md` — step-by-step final demo acceptance tests.
- `README_WINDOWS_START.md` — Windows commands and troubleshooting.
- `Government_Project_Report.docx` and `Government_Project_Presentation.pptx` — G1802 documentation.
- `DEMO_SCRIPT.md` — walkthrough for faculty review.

**Data integrity:** CPCB/OGD records = archived government snapshot (not a live station feed); Open-Meteo/CAMS = modelled environmental values; our XGBoost = experimental next-hour PM2.5 only. The current study uses the project-defined 50 km historical-site screening rule. Do not claim pollutants are live station measurements or that possible-source indicators establish causes.

If your MySQL database already has 570 stations and 3,990 readings, **do not run migration again**.
