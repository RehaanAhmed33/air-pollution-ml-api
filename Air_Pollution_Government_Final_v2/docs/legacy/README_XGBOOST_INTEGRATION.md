> **MySQL V5 note:** These are earlier feature instructions. The active database and startup instructions are in [`README_MYSQL.md`](README_MYSQL.md).

# XGBoost main-dashboard patch (no retraining)

The simplified dashboard now shows **our saved XGBoost historical predictions first**, followed by current Open-Meteo modelled pollutant concentrations and an increase/decrease graph. It does **not** call Open-Meteo's forecast and label that output as XGBoost.

## How to install on Windows

1. Keep your existing `final air poll` / V3.2 project, database and research files. **Back up** the previous `simple_location_dashboard.py` if you want.
2. Extract this ZIP. Copy `simple_location_dashboard.py` and `historical_xgboost_service.py` into your existing project directory alongside `simple_location_service.py`.
3. The genuine saved XGBoost predictions must be available at one of these paths:

   - `%USERPROFILE%\final_project_results\validation_v2\test_predictions_with_baselines.csv` (**recommended; created when historical evaluation was run on your laptop**).
   - `<project>\historical_results\test_predictions_with_baselines.csv` (copy the file here if it isn't in the default results folder).
   - Or `<project>\historical_results\xgboost_test_predictions.csv` (with or without companion `test_predictions_final.csv`).

   File must have an **`xgb_predicted`** column. The Random Forest `predicted` column is *not* substituted.

4. If your results folder is elsewhere, in Anaconda Prompt, set `AIR_PROJECT_RESULTS` for the current terminal only, e.g.:

   ```bat
   set "AIR_PROJECT_RESULTS=D:\MyProject\results"
   ```

   Use your own actual path; don't literally enter the example.

5. Launch the dashboard from your existing extracted project folder:

   ```bat
   python -m pip install -r requirements_dashboard.txt
   python -m streamlit run simple_location_dashboard.py
   ```

6. Select Delhi, Hyderabad, etc. The dashboard finds the nearest **evaluated historical location** with XGBoost saved predictions within 50 km. You will see the XGBoost number, recorded target time, measured actual (when available), and historical prediction graph.

   **Not a new live XGBoost forecast:** if the selected location has no nearby historical test site or if the saved XGBoost results file is missing, the app says so rather than inventing an output. The new main dashboard does not need the Joblib file merely to **display saved XGBoost results**; it does **not rerun** the model. For fresh inference later, the saved bundle plus all compatible 32 inputs, including 168 hours of real PM2.5 history, are required.

## Testing

```bat
python -m unittest discover -s tests_xgboost -v
python -m unittest discover -s tests_simple -v
```

## Provenance

- **Our XGBoost:** precomputed next-hour test predictions from `xgboost_test_predictions.csv` or `validation_v2/test_predictions_with_baselines.csv`. Original XGBoost model, not Open-Meteo, generated these archived outputs.
- **Current location pollutant estimates and red/green graph:** Open-Meteo/CAMS modelled hourly concentrations, not CPCB sensor measurements.
- **Optional provider forecast:** shown only in an explicitly labelled expander; not our model.
- **SQLite government records:** archived summary values with unverified concentration units and averaging period. Not used for XGBoost.
- **Historical anomaly review:** remains available in existing research dashboard; red/green graph shows hourly changes only.
