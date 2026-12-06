# Air Pollution Intelligence — V4 experimental XGBoost integration

## What V4 changes

**The main location dashboard now attempts a new prediction using YOUR trained XGBoost.** It no longer only shows the external provider's next-hour forecast. It still shows archived, historically evaluated XGBoost predictions and modelled pollutant trends separately.

Inputs are assembled as follows:

- Geocode a chosen Indian city or accept latitude/longitude.
- Request 9 days of hourly modelled air-quality conditions from Open-Meteo/CAMS. Use current PM2.5 + 168 previous hourly PM2.5 values to build the model's lag/rolling features.
- Request same-hour modelled Open-Meteo weather; timestamps must match exactly.
- Use hourly modelled pollutant inputs with explicit units; **never substitute raw CPCB AQI-feed summaries for concentrations**.
- Treat the CAMS `dust` variable as incompatible with training `Dust_ugm3`; estimate that feature from **pre-2025 training-period historical analogues**. Similarly estimate individual absent pollutant/weather inputs using known values, location, time, and historical similarity.
- Permit at most 12 isolated gaps in the 168 previous modelled PM2.5 hours (maximum 3 consecutive); fill those by *time interpolation only among timestamps at or before the input hour*. Current PM2.5 is mandatory. **Do not generate 168 synthetic station observations from a single reading.**
- Build exactly the 32 features saved for XGBoost, compare those names against the model's feature list, and call the trained model using the local `xgboost_advanced.joblib` if provided or the previously deployed `/predict` API.
- Display the XGBoost output under **EXPERIMENTAL**, with estimated-field provenance, input time, target time, nearest training-site distance and an out-of-coverage warning when applicable.

**The resulting number is from YOUR XGBoost, but it is NOT field-validated live-station forecasting.** Historical modelled inputs and historical estimated features differ from the 2025 training/test features; historical R² must not be claimed as accuracy for this new path. Historical saved XGBoost outputs remain in section 2, and the hourly increase/decrease bars remain Open-Meteo modelled changes.

## Installation (Windows / Anaconda Prompt)

1. Extract the whole ZIP into a folder named `Air_Pollution_XGBoost_Experimental_v4` in your Windows user folder. Do not copy its contents over old project folders; keep them as backups.
2. Open **Anaconda Prompt**.
3. Run:

```bat
cd /d "%USERPROFILE%\Air_Pollution_XGBoost_Experimental_v4"
python -m pip install -r requirements_dashboard.txt
python -m streamlit run simple_location_dashboard.py
```

4. Open `http://localhost:8501`, enter **Delhi** or **Hyderabad**, and click **Show pollution results**.
5. The top section should display `OUR XGBoost next-hour PM2.5` when the API/model and environmental data are accessible. You can inspect every input and its origin.

### Strongly recommended: use the actual local saved model

If you still have `xgboost_advanced.joblib` from model training, copy it into the **same folder as `simple_location_dashboard.py`**. The code will use it first rather than waiting for the Render API.

To run with the local saved bundle, your Python environment also needs `joblib`, `xgboost` and `scikit-learn`. Usually these are installed already if you trained the models in that Anaconda environment. If not:

```bat
python -m pip install joblib scikit-learn xgboost
```

**Never copy API keys into the project code or screenshots.** The dashboard does not need a government API key for this experimental path.

### If you don't have the local saved model

The app calls the existing deployed trained-model API at `https://air-pollution-ml-api.onrender.com` using `/features` and `/predict`, with strict schema checks. The free Render host may sleep or time out. A timeout means **no prediction was generated**, and the app displays a clear error. You can set `XGBOOST_API_URL` to your own compatible deployment if needed.

### Historical predictions

Copy the final evaluation CSV containing an **`xgb_predicted`** column into `historical_results/test_predictions_with_baselines.csv`, or keep the existing `final_project_results/validation_v2/test_predictions_with_baselines.csv` where the dashboard can find it. The cleaned ZIP does **not** include the original saved Joblib model or the full historical test dataset. Do not relabel Random Forest `predicted` as XGBoost.

### Database

The previously imported SQLite file lives in `data/air_pollution_monitoring.db` and remains available. Its government CSV snapshots have unverified units and time aggregation, so they are **not automatically used as XGBoost inputs**.

## Test the new code

```bat
python -m unittest discover -s tests_live -v
python -m unittest discover -s tests_xgboost -v
python -m unittest discover -s tests -v
python -m unittest discover -s tests_simple -v
```

The offline tests use mocked API responses and **do not establish live API availability or model accuracy**.

## Historical-imputation spot check

`historical_input_reference.csv.gz` contains 16,800 sampled, historical original-dataset rows with timestamps before 1 January 2025 (no future test-period examples). The script `evaluate_imputation.py` masks 120 random held-out rows and compares analogous historic estimation against a global historical median.

See `imputation_validation.csv` for MAE by variable. This measures missing-value estimation **on historical rows only**, and does NOT validate whether modelled Open-Meteo values match the original dataset. No arbitrary user-visible pollutant numbers are hard-coded.

## Research analysis / report

Run `air_quality_v3_dashboard.py` from this same folder for the research dashboards, baselines, anomalies, database pages, and historical results. The original trained models and their saved evaluation are NOT modified.

## Main limitation

We still have no verified CPCB/SPCB 168-hour hourly sensor history with compatible units and definitions. The V4 one-hour forecast is a modelled-input, cross-source **experimental XGBoost output**, not a validated government decision-support forecast. The strongest academic results remain the correctly timestamped 2025 XGBoost/Random Forest evaluation and anomaly interpretation.
