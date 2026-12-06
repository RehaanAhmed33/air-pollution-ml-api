> **MySQL V5 note:** These are earlier feature instructions. The active database and startup instructions are in [`README_MYSQL.md`](README_MYSQL.md).

# Version 4.3 – Cleaner user interface

This is a presentation-only update of Version 4.2.

- Our trained XGBoost remains the main next-hour PM2.5 prediction.
- Keeps a single short experimental-input disclosure directly below the heading.
- Removes repeated warnings and the duplicate footer notice.
- Keeps actual source labels in pollutant values, archive data, and historical tests.
- Keeps the alert logic, existing predictor, references, and database unchanged.

## Windows setup

To use the full ZIP, extract the folder and run:

```bat
cd /d "%USERPROFILE%\Air_Pollution_XGBoost_Clean_UI_v4_3"
python -m streamlit run simple_location_dashboard.py
```

To update an existing Version 4.2 installation, replace only `simple_location_dashboard.py` with the one in this archive, then restart Streamlit.

This does not establish live prediction accuracy.
