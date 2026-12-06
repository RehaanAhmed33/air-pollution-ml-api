"""Framework-independent prediction service. Reuses features.build_features so serving == training."""
import sys, os
from pathlib import Path
import numpy as np, pandas as pd, joblib
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import features as F

BUNDLE = joblib.load(ROOT / "models" / "best_model.joblib")
HISTORY = pd.read_csv(ROOT / "models" / "history_clean.csv", parse_dates=["timestamp"]).set_index("timestamp")
MIN_HISTORY = 6      # lag-6 needs 6 prior hourly CO readings
MAX_HISTORY = 12     # longest rolling window
PREV_COLS = F.SENSORS + F.REFERENCE + F.WEATHER


def info():
    return {"model": BUNDLE["name"], "params": BUNDLE["params"], "target": F.TARGET, "horizon": "1 hour ahead",
            "n_features": len(BUNDLE["features"]), "trained_through": BUNDLE["train_end"],
            "co_training_range": BUNDLE["co_train_range"], "anomaly_threshold_robust_z": BUNDLE["threshold_z"]}


def _features(timestamp, co_history, prev_hour):
    """co_history: CO readings for hours t-n..t-1 (oldest first; None = missing). prev_hour: dict of last-hour sensor/weather values."""
    if not (MIN_HISTORY <= len(co_history) <= MAX_HISTORY):
        raise ValueError(f"co_history must contain {MIN_HISTORY}-{MAX_HISTORY} hourly readings (oldest first, most recent last)")
    missing = [c for c in PREV_COLS if c not in prev_hour or prev_hour[c] is None]
    if missing:
        raise ValueError(f"missing last-hour values: {missing}")
    t = pd.Timestamp(timestamp).floor("h")
    idx = pd.date_range(end=t, periods=len(co_history) + 1, freq="h")
    df = pd.DataFrame(index=idx, columns=[F.TARGET] + PREV_COLS, dtype=float)
    df.loc[idx[:-1], F.TARGET] = [np.nan if v is None else float(v) for v in co_history]
    for c in PREV_COLS:
        df.loc[idx[-2], c] = float(prev_hour[c])   # information as of t-1 only
    X = F.build_features(df).loc[[t]][BUNDLE["features"]]
    if X.isna().any(axis=1).iloc[0]:
        bad = X.columns[X.isna().iloc[0]].tolist()
        raise ValueError(f"not enough valid history to compute features: {bad} (CO lags 1,2,3,6 must be present)")
    return X


def predict(timestamp, co_history, prev_hour):
    X = _features(timestamp, co_history, prev_hour)
    yhat = max(0.0, float(BUNDLE["model"].predict(X)[0]))
    lo, hi = BUNDLE["co_train_range"]
    notes = []
    if any(v is not None and v > hi for v in co_history):
        notes.append("input CO exceeds the maximum seen in training; extrapolation is unreliable")
    return {"timestamp": str(pd.Timestamp(timestamp).floor("h")), "predicted_CO_mg_m3": round(yhat, 3), "notes": notes}


def check_anomaly(timestamp, co_history, prev_hour, actual):
    p = predict(timestamp, co_history, prev_hour)
    res = float(actual) - p["predicted_CO_mg_m3"]
    z = 0.6745 * (res - BUNDLE["residual_median"]) / BUNDLE["residual_mad"]
    sev = "normal" if abs(z) <= 3.5 else "moderate" if abs(z) <= 5 else "high" if abs(z) <= 8 else "extreme"
    return {**p, "actual_CO_mg_m3": float(actual), "residual": round(res, 3), "robust_z": round(float(z), 2), "severity": sev,
            "is_anomaly": sev != "normal",
            "caveat": "A flag marks an unusual observation relative to the model, not a confirmed pollution event."}


def _candidates():
    """Hours with 12 prior CO readings and complete previous-hour sensors (vectorised, computed once)."""
    h = HISTORY
    co_ok = h[F.TARGET].notna()
    hist_ok = co_ok.shift(1).rolling(12).sum() == 12          # t-12..t-1 all present
    prev_ok = h[PREV_COLS].notna().all(axis=1).shift(1, fill_value=False)
    return list(h.index[co_ok & hist_ok & prev_ok])

_CAND = _candidates()


def sample(i=None):
    """A real example from the dataset for the UI demo."""
    h = HISTORY
    rng = np.random.default_rng(i)
    t = _CAND[int(rng.integers(len(_CAND)))]
    hist = h[F.TARGET].loc[t - pd.Timedelta("12h"):t - pd.Timedelta("1h")].round(2).tolist()
    prev = h.loc[t - pd.Timedelta("1h"), PREV_COLS].round(3).to_dict()
    return {"timestamp": str(t), "co_history": hist, "prev_hour": prev, "actual_CO": float(h.loc[t, F.TARGET])}
