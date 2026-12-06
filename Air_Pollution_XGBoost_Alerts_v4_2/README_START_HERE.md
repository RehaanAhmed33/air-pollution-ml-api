# Air Pollution — Version 4.1 (Simplified Dashboard Layout)

**This update changes only the presentation order** in `simple_location_dashboard.py`. It preserves the experimental XGBoost inference, its 32 features, pollutant API calls, history checks, optional historical evaluation, and database.

## Main screen order

1. Our trained XGBoost experimental next-hour PM2.5 forecast.
2. Current modelled pollutant values for the selected location.
3. PM2.5 increase/decrease graph from Open-Meteo modelled history.
4. **Expandable** saved historical XGBoost accuracy/prediction graph.
5. **Expandable** external Open-Meteo next-hour comparison.
6. **Expandable** archived government CSV station readings.

## Windows / Anaconda Prompt

Extract `Air_Pollution_XGBoost_Experimental_v4_1.zip` to your Windows user directory, keeping Version 4 as a backup.

```bat
cd /d "%USERPROFILE%\Air_Pollution_XGBoost_Experimental_v4_1"
python -m pip install -r requirements_dashboard.txt
python -m streamlit run simple_location_dashboard.py
```

Open `http://localhost:8501` and enter a location. You can also copy only `simple_location_dashboard.py` into your already working Version 4 folder.

The app uses `xgboost_advanced.joblib` if you place it beside the dashboard, otherwise it attempts your existing Render XGBoost API. If you need the saved historical test comparison, keep the results CSV containing `xgb_predicted` in your normal `final_project_results` folder or set `AIR_PROJECT_RESULTS`.

## Scientific note

The live XGBoost number is **experimental** because its environmental inputs come from Open-Meteo/CAMS models and historical estimates, not a verified continuous CPCB station series. The graph shows modelled hourly changes, not independently confirmed incidents. Historical test accuracy is not a guarantee of live accuracy.
