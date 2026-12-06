**V4.1 NOTE:** Main screen order is: experimental XGBoost prediction → modelled pollutant values → PM2.5 change graph. Historical XGBoost predictions and external Open-Meteo forecasts are optional expandable sections. See README_START_HERE.md for current instructions.

# Final Air Pollution — Project Package

This package preserves the working **V3.2 multi-pollutant monitoring dashboard**, the **simple location dashboard**, the **SQLite monitoring database**, and the **recalibrated anomaly-review page**. Temporary Python bytecode, legacy examples, obsolete V2 dashboard, and redundant older setup guides were removed.

## Run on Windows (Anaconda Prompt)

Extract this ZIP to any folder, open Anaconda Prompt and navigate to the extracted folder, then run:

```bat
python -m pip install -r requirements_dashboard.txt
python -m streamlit run simple_location_dashboard.py
```

**Version 4:** The simple dashboard first attempts an **experimental next-hour prediction from OUR trained XGBoost** using 169 hours of hourly modelled PM2.5 (current plus 168 prior), modelled weather/pollutants, and validated historical-analogue estimates for any individually missing features. The XGBoost inference uses an optional local `xgboost_advanced.joblib` bundle or the previously deployed `/predict` API. This number is **not a field-validated live-station forecast**: its inputs are modelled/estimated. The dashboard also shows historical saved XGBoost evaluation, current modelled pollutant values, and an hourly increase/decrease graph. Open-Meteo's own next-hour estimate is shown only as a clearly labelled optional comparison.

For the historical research dashboard and station/weather tabs instead:

```bat
python -m streamlit run air_quality_v3_dashboard.py
```

Its **Multi Pollutant Database** and **Anomaly Review** pages appear in Streamlit's sidebar. The supplied SQLite database at `data/air_pollution_monitoring.db` already includes one government CSV snapshot. The original CSV has **unknown units and averaging periods**, so raw values must not be fed into the ML model. The database is a local data archive, not a validated 168-hour hourly station history.

### Important: historical evaluation source files are separate

This ZIP does **not** contain the original historical data/results directory, test prediction CSVs, or trained `.joblib` model files. The research dashboard reads evaluation outputs from an external results directory. Before launching it, set:

```bat
set "AIR_PROJECT_RESULTS=FULL_PATH_TO_YOUR_final_project_results_FOLDER"
```

The folder should contain `validation_v2/metrics_same_rows.csv`, `validation_v2/test_predictions_with_baselines.csv`, and related saved outputs. If your existing results need to be rebuilt, run:

```bat
python evaluate_saved_results.py --results "FULL_PATH_TO_YOUR_final_project_results_FOLDER"
```

The `api` directory contains **candidate FastAPI source files**, not a self-contained runnable deployed backend: it expects `api/xgboost_advanced.joblib` to be supplied separately. Do not publicly deploy or overwrite the existing Render service before validating locally. Do not embed API keys into source or ZIP files.

### Tests

```bat
python -m unittest discover -s tests -v
python -m unittest discover -s tests_simple -v
```

### What's included

- `simple_location_dashboard.py`, `simple_location_service.py`: simplified location-based application
- `air_quality_v3_dashboard.py`: historical ML evaluation and monitoring dashboard
- `pages/`: SQLite multi-pollutant page and scientific anomaly review
- `data/air_pollution_monitoring.db`: saved government CSV snapshot
- `anomaly_review/`: recalibrated flags, episode table, and limitations summary
- `pollution_sources.py`, `station_services.py`: optional provider and weather connectors
- `feature_builder.py`: strict pretrained XGBoost feature generation
- `api/`: API candidate source (model artifact not included)
- `evaluate_saved_results.py`: historical metric evaluation script
- `tests/`, `tests_simple/`: offline tests

See `README_SIMPLE_LOCATION.md` and `README_V3_2_CSV_FALLBACK.md` for more background.


**V4 instructions:** Read `README_START_HERE.md` first for the actual installation steps, input sources, validation limits, and tests.
