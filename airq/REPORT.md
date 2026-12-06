# Air Quality (UCI) – CO(GT) Forecasting and Anomaly Detection

All numbers below come from `outputs/run_log.txt`, `outputs/summary.json` and the CSVs in `outputs/`. Re-run with `python analysis.py`.

## 1. Dataset and preprocessing
- 9,357 hourly rows × 15 columns, 2004-03-10 18:00 → 2005-04-04 14:00. Timestamps are perfectly regular (every step is exactly 1 h), no duplicate rows or timestamps. `Date` + `Time` were combined into one timestamp.
- `-200` is the dataset's missing-value sentinel (not a real measurement) → converted to NaN. Missingness: NMHC(GT) 90.2 % (dropped as unusable), CO(GT) 18.0 %, NOx(GT) 17.5 %, NO2(GT) 17.5 %, every other column 3.9 % (366 hours where *all* sensors are off at once, i.e. whole-station outages).
- CO(GT) has 187 gaps; the longest is 173 hours. Values were **not interpolated**: filling the target would invent the quantity being predicted. Instead, lag features are true time offsets on an explicit hourly grid, and rows with missing target or features are excluded. Sensor inputs only get a causal forward-fill of ≤3 h (past data only).

## 2. EDA – key findings
- CO(GT): mean 2.15, median 1.8, max 11.9 mg/m³, right-skewed (skew 1.37).
- Strongest correlations with CO(GT): C6H6(GT) 0.93, PT08.S2 0.92, PT08.S1 0.88, PT08.S5 0.85, NOx(GT) 0.80, PT08.S3 −0.70. Temperature, RH and AH are essentially uncorrelated with CO (|r| ≤ 0.05) in this dataset.
- Strong daily cycle (evening peak at 18–20 h, mean 3.4–3.7; also a morning peak) and a weekday/weekend difference; monthly means range 1.2–2.8 (lowest Aug 2004 and Apr 2005, highest Oct–Dec 2004). Figures: `outputs/figures/eda_*.png`.
- Caveat: C6H6(GT) and the PT08 columns are co-located instruments that respond to the same traffic emissions, so high correlation is shared-source, not causal.

## 3. Feature engineering (28 features, no leakage)
Task: predict CO(GT) at hour *t* using only information up to *t−1*.
- CO lags 1, 2, 3, 6 h; rolling mean/std over 3, 6, 12 h computed on the series shifted by one hour (need ≥50 % of window observed).
- All sensor, reference-gas and weather columns **lagged 1 h** (using their concurrent values would be nowcasting, not forecasting).
- Calendar features of the target hour: hour, sin/cos(hour), day of week, month, day, weekend flag.
- Lags of 12 h and 24 h and a 24 h rolling window were tried first, but with 18 % missing CO they left only 3,424 usable rows, so they were dropped; 6,485 rows are usable (2,872 excluded).
- Effect of irregularity: timestamps are regular, but gaps are long, so lag features exist only for hours with enough recent history. The test series therefore has holes and the model is never asked to forecast across an outage.

## 4–5. Models and evaluation
Target: **CO(GT)**, because it is the most health-relevant, has a clear daily cycle, and (unlike NMHC) has enough reference measurements. Benzene would be easier but is correlated 0.98 with PT08.S2, so it would be a near-trivial target.

Chronological split on usable rows (60/20/20): train 2004-03-11 → 2004-11-21 (3,891 rows), validation → 2005-02-01 (1,297), test 2005-02-01 → 2005-04-04 (1,297). Hyper-parameters were chosen by validation RMSE (grid search); the chosen configuration was then refit on train+validation and scored once on the untouched test set.

| Model | Val RMSE | Test MAE | Test MSE | Test RMSE | Test R² |
|---|---|---|---|---|---|
| Persistence baseline (CO[t−1]) | 0.885 | 0.522 | 0.646 | 0.804 | 0.612 |
| Linear Regression | 0.814 | 0.434 | 0.378 | 0.615 | 0.773 |
| Random Forest | 0.807 | 0.404 | 0.337 | 0.580 | 0.798 |
| Gradient Boosting | 0.816 | 0.434 | 0.370 | 0.609 | 0.778 |
| **HistGradientBoosting** | **0.784** | **0.391** | **0.317** | **0.563** | **0.809** |

XGBoost is not installed here (and package installs are blocked), so it was skipped; scikit-learn's HistGradientBoosting is a comparable histogram-boosting substitute, and `analysis.py` adds XGBoost automatically if it is installed. Best model by validation and test RMSE: **HistGradientBoosting** (300 iterations, learning rate 0.03, 8 leaf nodes). It beats the persistence baseline by 30 % in RMSE, but the margins between the top three models are modest and come from one test split, so the ranking should not be over-read.

Most useful features (permutation importance, ΔRMSE): CO_lag1 (0.70) ≫ hour_sin (0.07), hour_cos (0.07), PT08.S1(CO)_lag1 (0.065), PT08.S2(NMHC)_lag1 (0.056), hour, NOx(GT)_lag1, day of week.

## 6. Anomaly detection
Residual = actual − predicted on the test period. Residuals have median −0.07, MAD 0.24, std 0.56, skew 1.0, excess kurtosis 3.1: right-skewed and heavy-tailed, so a standard-deviation rule would be inflated by the very outliers being sought. A **robust modified z-score** (0.6745·(r − median)/MAD) with threshold **|z| > 3.5** (Iglewicz–Hoaglin) was used. Severity: moderate 3.5–5, high 5–8, extreme > 8.

**69 of 1,297 test hours (5.3 %) were flagged**: 52 moderate, 16 high, 1 extreme; 54 higher than expected, 15 lower. They group into 52 episodes. Flagged hours cluster at 19–20 h (28 hours) and 9 h (12 hours), the traffic peaks. Full table: `outputs/anomalies.csv`; episodes: `outputs/anomaly_episodes.csv`; plots: `anomalies_timeseries.png`, `residual_distribution.png`.

Largest: 2005-02-03 18:00 (actual 6.7 vs 3.68 predicted, z = 8.7), 2005-02-02 09:00 (6.7 vs 3.95), 2005-03-24 19–20 h (5.9 and 7.5 vs 3.4 and 5.5).

## 7. Interpretation (what can and cannot be concluded)
There is no ground truth for pollution events, so nothing here is *confirmed*. Each episode was labelled by transparent rules: data-limitation flags (sensor outage or ≥6 missing CO readings in the prior 24 h, value above training maximum, near-floor value) and corroboration by concurrent channels not used at time *t* (PT08.S1, NOx, C6H6 jumping in the same direction).
- 25 episodes: **candidate genuine pollution episodes (unconfirmed)**: ≥2 of 3 independent channels jump together with no data caveat. Because those sensors correlate 0.7–0.9 with CO this is supportive, not conclusive.
- 23 episodes: **unexplained unusual observations**: not corroborated and no data issue found.
- 2 episodes: **possible data limitation** and 2: **mixed** (corroborated, but follow a sensor outage or sparse CO history): 2005-02-12 00:00, 2005-03-11 12:00 and 22:00, 2005-03-13 19:00.
- Pattern to be careful with: 54 of 69 flags are upward spikes at rush hour, and |residual| grows with the predicted level (correlation 0.48), so a single threshold over-flags high-concentration hours. Many flags are probably "the model can't foresee a sudden traffic spike from lagged data" rather than abnormal pollution. Only 4 of the 52 episodes follow data gaps, so outages are not the main driver here.

## 9. Conclusion
- Predicted: hourly CO(GT), one hour ahead.
- Best model: HistGradientBoosting; test MAE 0.39, RMSE 0.56 mg/m³, R² 0.81 (persistence baseline: 0.52, 0.80, 0.61).
- Most useful variables: previous-hour CO, time of day, and previous-hour PT08.S1/S2 sensors and NOx; temperature/humidity contributed little.
- 69 anomalous hours (5.3 % of test), 52 episodes; about half are corroborated by other sensors and plausibly real rush-hour spikes, a few follow outages; none can be called confirmed.
- Limitations: only ~13 months, and the test period (Feb–Apr) is a single season, so seasonal generalisation is untested; 2,872 hours were unusable; one train/validation/test split; heteroscedastic residuals; PT08 sensors drift over time and are not calibrated against the reference after the initial period; no traffic, wind or event data.
- Improvements: time-series cross-validation, a quantile or variance-scaled residual threshold, wind/traffic covariates, drift-aware sensor features, multi-step horizons, XGBoost/LightGBM when installable.

## 10–16. ML app (FastAPI → UI → URL)
Saved model `models/best_model.joblib`; API (`app/main.py`, FastAPI): `GET /health`, `/model-info`, `/sample`, `POST /predict`, `/anomaly-check`; UI at `/`. Serving reuses `features.py`, so features match training to ~1e-14 (predictions can differ by up to 0.017 mg/m³ from floating-point noise in tree splits). `tests/test_api.py` passes 11/11 checks. Run locally: `pip install -r requirements.txt && ./run.sh` → http://127.0.0.1:8000. A `Dockerfile` is included for cloud hosting.
