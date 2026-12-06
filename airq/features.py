"""Shared data loading + feature engineering (used by training AND the API so they can't drift).

Forecast task: predict CO(GT) at hour t using ONLY information from hours <= t-1.
Calendar features of hour t are allowed (known in advance).
"""
import numpy as np
import pandas as pd

TARGET = "CO(GT)"
SENSORS = ["PT08.S1(CO)", "PT08.S2(NMHC)", "PT08.S3(NOx)", "PT08.S4(NO2)", "PT08.S5(O3)"]
REFERENCE = ["C6H6(GT)", "NOx(GT)", "NO2(GT)"]
WEATHER = ["T", "RH", "AH"]
CO_LAGS = [1, 2, 3, 6]
ROLL_WINDOWS = [3, 6, 12]
MIN_FRAC = 0.5  # rolling stats need >=50% of the window observed
SENSOR_FFILL_LIMIT = 3  # causal forward-fill of short sensor dropouts (past info only)


def load_raw(path):
    df = pd.read_excel(path)
    df["timestamp"] = pd.to_datetime(df["Date"].dt.strftime("%Y-%m-%d") + " " + df["Time"].astype(str))
    return df.drop(columns=["Date", "Time"]).sort_values("timestamp").reset_index(drop=True)


def clean(df):
    """-200 is the dataset's documented missing-value sentinel -> NaN. NMHC(GT) is ~91% missing -> dropped."""
    out = df.copy()
    num = out.columns.drop("timestamp")
    out[num] = out[num].replace(-200, np.nan)
    out = out.drop(columns=["NMHC(GT)"])
    out = out.set_index("timestamp").asfreq("h")  # explicit hourly grid; makes shifts = true time offsets
    return out


def build_features(clean_df):
    d = clean_df
    X = pd.DataFrame(index=d.index)
    y_hist = d[TARGET]
    for L in CO_LAGS:
        X[f"CO_lag{L}"] = y_hist.shift(L)
    past = y_hist.shift(1)  # rolling stats end at t-1 -> no leakage
    for w in ROLL_WINDOWS:
        X[f"CO_rollmean{w}"] = past.rolling(w, min_periods=max(2, int(np.ceil(w * MIN_FRAC)))).mean()
        X[f"CO_rollstd{w}"] = past.rolling(w, min_periods=max(2, int(np.ceil(w * MIN_FRAC)))).std()
    cols = SENSORS + REFERENCE + WEATHER
    filled = d[cols].ffill(limit=SENSOR_FFILL_LIMIT)
    for c in cols:
        X[f"{c}_lag1"] = filled[c].shift(1)
    idx = d.index
    X["hour"] = idx.hour
    X["dayofweek"] = idx.dayofweek
    X["month"] = idx.month
    X["day"] = idx.day
    X["is_weekend"] = (idx.dayofweek >= 5).astype(int)
    X["hour_sin"] = np.sin(2 * np.pi * idx.hour / 24)
    X["hour_cos"] = np.cos(2 * np.pi * idx.hour / 24)
    return X


def make_dataset(path):
    c = clean(load_raw(path))
    X = build_features(c)
    y = c[TARGET]
    ok = X.notna().all(axis=1) & y.notna()
    return c, X, y, ok
