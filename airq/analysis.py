"""End-to-end analysis: preprocessing report, EDA, model comparison, anomaly detection, model saving."""
import itertools, json, warnings
import numpy as np, pandas as pd, joblib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, seaborn as sns
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, HistGradientBoostingRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.inspection import permutation_importance
from features import *

warnings.filterwarnings("ignore")
SEED = 42
np.random.seed(SEED)
FIG, OUT = "outputs/figures/", "outputs/"
BLUE, ORANGE, GREY, RED = "#2a6fb0", "#d9822b", "#8a8f98", "#c0392b"
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .25, "axes.titleweight": "bold"})
def save(name): plt.tight_layout(); plt.savefig(FIG + name, dpi=130); plt.close()

# ---------------- 1. load & preprocessing report ----------------
raw = load_raw("AirQualityUCI.xlsx")
num = raw.columns.drop("timestamp")
rep = {"shape": list(raw.shape), "start": str(raw.timestamp.min()), "end": str(raw.timestamp.max()),
       "duplicate_rows": int(raw.duplicated().sum()), "duplicate_timestamps": int(raw.timestamp.duplicated().sum()),
       "hourly_steps_regular": bool((raw.timestamp.diff().dropna() == pd.Timedelta("1h")).all()),
       "sentinel_-200_counts": {c: int((raw[c] == -200).sum()) for c in num},
       "sentinel_-200_pct": {c: round(100 * (raw[c] == -200).mean(), 1) for c in num}}
c = clean(raw)
rep["rows_all_sensors_missing"] = int(c[SENSORS + WEATHER].isna().all(axis=1).sum())
rep["target"] = TARGET
rep["target_missing_pct"] = round(100 * c[TARGET].isna().mean(), 1)
# longest contiguous target gap
m = c[TARGET].isna(); runs = m.ne(m.shift()).cumsum()[m]
gap = runs.groupby(runs).size(); rep["longest_CO_gap_hours"] = int(gap.max()); rep["n_CO_gaps"] = int(len(gap))
print(json.dumps(rep, indent=1))

# ---------------- 2. EDA ----------------
poll = [TARGET, "C6H6(GT)", "NOx(GT)", "NO2(GT)"]
fig, ax = plt.subplots(2, 4, figsize=(15, 6))
for i, col in enumerate(poll):
    sns.histplot(c[col].dropna(), bins=40, ax=ax[0, i], color=BLUE); ax[0, i].set_title(col)
    sns.boxplot(x=c[col].dropna(), ax=ax[1, i], color=BLUE, fliersize=2)
save("eda_hist_box.png")
cm = c.corr()
plt.figure(figsize=(10, 8)); sns.heatmap(cm, annot=True, fmt=".2f", cmap="RdBu_r", center=0, annot_kws={"size": 7})
plt.title("Correlation (pairwise, -200 treated as missing)"); save("eda_corr.png")
fig, ax = plt.subplots(2, 1, figsize=(14, 6), sharex=True)
c[TARGET].plot(ax=ax[0], lw=.5, color=BLUE); ax[0].set_ylabel("CO(GT) mg/m³")
ax[1].fill_between(c.index, c[TARGET].isna().astype(int), step="mid", color=GREY); ax[1].set_ylabel("CO missing")
ax[0].set_title("Hourly CO(GT) and gaps"); save("eda_timeseries_gaps.png")
fig, ax = plt.subplots(1, 3, figsize=(15, 4))
h = c[TARGET].groupby(c.index.hour).agg(["mean", "std"]); ax[0].plot(h.index, h["mean"], color=BLUE); ax[0].fill_between(h.index, h["mean"] - h["std"], h["mean"] + h["std"], alpha=.2, color=BLUE); ax[0].set_title("CO by hour of day (mean ±1 sd)"); ax[0].set_xlabel("hour")
d = c[TARGET].groupby(c.index.dayofweek).mean(); ax[1].bar(["Mon","Tue","Wed","Thu","Fri","Sat","Sun"], d.values, color=BLUE); ax[1].set_title("CO by weekday")
mo = c[TARGET].groupby(c.index.to_period("M")).mean(); ax[2].plot(mo.index.astype(str), mo.values, marker="o", color=BLUE); ax[2].set_title("Monthly mean CO"); ax[2].tick_params(axis="x", rotation=60)
save("eda_seasonality.png")
fig, ax = plt.subplots(1, 4, figsize=(16, 4))
for a, col in zip(ax, ["T", "RH", "AH", "PT08.S1(CO)"]):
    a.scatter(c[col], c[TARGET], s=3, alpha=.3, color=BLUE); a.set_xlabel(col); a.set_ylabel(TARGET)
    a.set_title(f"r = {c[[col, TARGET]].corr().iloc[0,1]:.2f}")
save("eda_scatter.png")
eda = {"CO_describe": c[TARGET].describe().round(3).to_dict(),
       "corr_with_CO": cm[TARGET].drop(TARGET).round(3).sort_values(ascending=False).to_dict(),
       "peak_hours": h["mean"].nlargest(3).round(2).to_dict(), "monthly_mean_CO": {str(k): round(v, 2) for k, v in mo.items()},
       "CO_skew": round(float(c[TARGET].skew()), 2)}

# ---------------- 3. features / split ----------------
c, X, y, ok = make_dataset("AirQualityUCI.xlsx")
Xu, yu = X[ok], y[ok]
n = len(Xu); i1, i2 = int(.6 * n), int(.8 * n)
tr, va, te = slice(0, i1), slice(i1, i2), slice(i2, n)
Xtr, ytr, Xva, yva, Xte, yte = Xu.iloc[tr], yu.iloc[tr], Xu.iloc[va], yu.iloc[va], Xu.iloc[te], yu.iloc[te]
split = {k: {"rows": len(v), "start": str(v.index.min()), "end": str(v.index.max())} for k, v in
         {"train": Xtr, "validation": Xva, "test": Xte}.items()}
print(split)
feat_summary = {"n_features": X.shape[1], "usable_rows": int(n), "dropped_rows": int(len(X) - n), "features": list(X.columns)}

# ---------------- 4/5. models ----------------
def metrics(yt, yp):
    mse = mean_squared_error(yt, yp)
    return {"MAE": mean_absolute_error(yt, yp), "MSE": mse, "RMSE": np.sqrt(mse), "R2": r2_score(yt, yp)}

def tune(name, make, grid):
    best, bp = None, None
    for vals in itertools.product(*grid.values()):
        p = dict(zip(grid, vals)); mdl = make(**p).fit(Xtr, ytr)
        s = mean_squared_error(yva, mdl.predict(Xva))
        if best is None or s < best: best, bp = s, p
    print(name, "best params", bp, "val RMSE", round(np.sqrt(best), 4)); return bp

cands = {
 "Linear Regression": (lambda: make_pipeline(StandardScaler(), LinearRegression()), {}),
 "Random Forest": (lambda **p: RandomForestRegressor(random_state=SEED, n_jobs=-1, **p),
                   {"n_estimators": [200, 400], "max_depth": [6, 12, None], "min_samples_leaf": [1, 5]}),
 "Gradient Boosting": (lambda **p: GradientBoostingRegressor(random_state=SEED, **p),
                       {"n_estimators": [150, 300], "learning_rate": [.03, .1], "max_depth": [2, 3, 4], "subsample": [.8]}),
 "HistGradientBoosting (XGBoost substitute)": (lambda **p: HistGradientBoostingRegressor(random_state=SEED, **p),
                       {"max_iter": [150, 300], "learning_rate": [.03, .1], "max_leaf_nodes": [8, 31], "l2_regularization": [0, 1]}),
}
try:
    from xgboost import XGBRegressor
    cands["XGBoost"] = (lambda **p: XGBRegressor(random_state=SEED, n_jobs=-1, **p),
                        {"n_estimators": [200, 400], "learning_rate": [.03, .1], "max_depth": [3, 5]})
except ImportError:
    print("xgboost not installed -> skipped (HistGradientBoosting used as comparable substitute)")

rows, fitted, params = [], {}, {}
base_pred = Xte["CO_lag1"]  # persistence baseline: CO(t) = CO(t-1)
rows.append({"Model": "Persistence baseline (CO[t-1])", "Val RMSE": np.sqrt(mean_squared_error(yva, Xva["CO_lag1"])), **metrics(yte, base_pred)})
for name, (mk, grid) in cands.items():
    p = tune(name, mk, grid) if grid else {}
    val_rmse = np.sqrt(mean_squared_error(yva, mk(**p).fit(Xtr, ytr).predict(Xva)))
    final = mk(**p).fit(pd.concat([Xtr, Xva]), pd.concat([ytr, yva]))  # refit on train+val, test untouched
    fitted[name], params[name] = final, p
    rows.append({"Model": name, "Val RMSE": val_rmse, **metrics(yte, final.predict(Xte))})
perf = pd.DataFrame(rows).set_index("Model").round(4); perf.to_csv(OUT + "model_comparison.csv"); print(perf)
best_name = perf.drop(index=perf.index[0])["RMSE"].idxmin(); best = fitted[best_name]; print("BEST:", best_name)
pred = pd.Series(best.predict(Xte), index=Xte.index)

yg, pg = yte.asfreq("h"), pred.asfreq("h")  # NaN-fill gaps so lines break instead of bridging outages
fig, ax = plt.subplots(2, 1, figsize=(15, 7))
ax[0].plot(yg.index, yg, lw=.8, color=GREY, label="Actual"); ax[0].plot(pg.index, pg, lw=.8, color=BLUE, label=f"Predicted ({best_name})")
ax[0].set_title("Actual vs predicted CO(GT), test period (gaps = unusable hours)"); ax[0].legend(); ax[0].set_ylabel("mg/m³")
ax[1].scatter(yte, pred, s=5, alpha=.4, color=BLUE); lim = [0, max(yte.max(), pred.max())]; ax[1].plot(lim, lim, color=ORANGE); ax[1].set_xlabel("Actual"); ax[1].set_ylabel("Predicted")
save("actual_vs_predicted.png")
zoom = yte.index[:24*10]
plt.figure(figsize=(14, 4)); plt.plot(yte.loc[zoom], marker=".", color=GREY, label="Actual"); plt.plot(pred.loc[zoom], marker=".", color=BLUE, label="Predicted"); plt.legend(); plt.title("First ~10 test days (zoom)"); save("actual_vs_predicted_zoom.png")

# importance (permutation on test, best model)
pi = permutation_importance(best, Xte, yte, n_repeats=10, random_state=SEED, scoring="neg_root_mean_squared_error")
imp = pd.Series(pi.importances_mean, index=Xte.columns).sort_values(ascending=False); imp.to_csv(OUT + "feature_importance.csv")
plt.figure(figsize=(8, 7)); imp.head(15)[::-1].plot.barh(color=BLUE); plt.title("Permutation importance (ΔRMSE, test)"); save("feature_importance.png")

# ---------------- 6. anomalies ----------------
res = yte - pred
med = res.median(); mad = np.median(np.abs(res - med)); rz = 0.6745 * (res - med) / mad   # modified z-score
THR = 3.5   # Iglewicz & Hoaglin recommendation
flag = rz.abs() > THR
sev = pd.cut(rz.abs(), [0, THR, 5, 8, np.inf], labels=["normal", "moderate", "high", "extreme"])
fig, ax = plt.subplots(1, 2, figsize=(13, 4))
sns.histplot(res, bins=60, ax=ax[0], color=BLUE); ax[0].axvline(med + THR * mad / .6745, color=RED, ls="--"); ax[0].axvline(med - THR * mad / .6745, color=RED, ls="--"); ax[0].set_title("Residuals (actual − predicted), dashed = ±3.5 robust-z")
from scipy import stats; stats.probplot(res, plot=ax[1]); ax[1].set_title("Residual Q-Q plot")
save("residual_distribution.png")
plt.figure(figsize=(15, 5)); plt.plot(yg.index, yg, lw=.7, color=GREY, label="Actual"); plt.plot(pg.index, pg, lw=.7, color=BLUE, label="Predicted")
plt.scatter(yte.index[flag], yte[flag], s=28, color=RED, zorder=5, label=f"Anomaly (n={int(flag.sum())})"); plt.legend(); plt.title("Anomalies on CO(GT) test series"); save("anomalies_timeseries.png")
an = pd.DataFrame({"actual": yte, "predicted": pred.round(3), "residual": res.round(3), "robust_z": rz.round(2), "severity": sev})[flag]
an["direction"] = np.where(an.residual > 0, "higher than expected", "lower than expected")

# ---------------- 7. interpretation ----------------
# episodes = consecutive flagged hours (<=2h apart merged)
t = an.index.to_series(); ep = (t.diff() > pd.Timedelta("2h")).cumsum(); an["episode"] = ep.values + 1
hist_all = c[TARGET]
d1 = lambda col: (c[col] - c[col].shift(1))
corr_cols = ["PT08.S1(CO)", "NOx(GT)", "C6H6(GT)"]; q90 = {k: d1(k).abs().quantile(.9) for k in corr_cols}
train_max = ytr.max(); gaps = c[SENSORS + WEATHER].isna().all(axis=1)
def interpret(g):
    ts0, ts1 = g.index.min(), g.index.max(); sgn = np.sign(g.residual.median()); notes, flags = [], []
    # data-limitation checks
    win = slice(ts0 - pd.Timedelta("24h"), ts0)
    if gaps.loc[win].any(): flags.append("sensor outage in previous 24 h (features partly forward-filled)")
    if hist_all.loc[win].isna().sum() >= 6: flags.append("≥6 missing CO readings in previous 24 h (rolling stats rest on sparse data)")
    if g.actual.max() > train_max: flags.append("actual exceeds max CO seen in training")
    if (g.actual.min() <= 0.3): flags.append("near-floor CO value (possible detection-limit/stuck reading)")
    # corroboration by independent concurrent channels (not used at time t in the model)
    agree = 0
    for k in corr_cols:
        dd = d1(k).loc[ts0:ts1]
        if (np.sign(dd) == sgn).mean() >= .5 and (dd.abs() > q90[k]).any(): agree += 1
    if agree >= 2: notes.append(f"{agree}/3 independent channels (PT08.S1, NOx, C6H6) show a same-direction jump")
    hrs = sorted(set(g.index.hour))
    if flags and agree >= 2: cls = "Mixed: corroborated by other channels but data-limitation caveats"
    elif flags: cls = "Possible data limitation"
    elif agree >= 2: cls = "Candidate genuine pollution episode (unconfirmed)"
    else: cls = "Unexplained unusual observation"
    return pd.Series({"start": ts0, "end": ts1, "hours_flagged": len(g), "direction": g.direction.iloc[0], "peak_|z|": g.robust_z.abs().max(),
                      "max_actual": g.actual.max(), "min_actual": g.actual.min(), "hours_of_day": ",".join(map(str, hrs)),
                      "corroborating_channels": agree, "data_flags": "; ".join(flags) or "-", "interpretation": cls})
episodes = an.groupby("episode").apply(interpret).sort_values("peak_|z|", ascending=False)
an.to_csv(OUT + "anomalies.csv"); episodes.to_csv(OUT + "anomaly_episodes.csv")
print(an.severity.value_counts()); print(episodes.interpretation.value_counts())

# ---------------- save artefacts ----------------
joblib.dump({"model": best, "features": list(X.columns), "name": best_name, "params": params[best_name],
             "residual_median": float(med), "residual_mad": float(mad), "threshold_z": THR,
             "train_end": str(Xva.index.max()), "co_train_range": [float(yu.min()), float(yu.max())]}, "models/best_model.joblib")
# reference history so the API can build features for a chosen timestamp
c.reset_index().to_csv("models/history_clean.csv", index=False)
summary = {"report": rep, "eda": eda, "split": split, "features": feat_summary, "best_model": best_name, "best_params": params[best_name],
           "performance": perf.reset_index().to_dict("records"), "top_features": imp.head(10).round(4).to_dict(),
           "residual": {"median": float(med), "mad": float(mad), "std": float(res.std()), "skew": float(res.skew()), "kurtosis": float(res.kurt()),
                        "corr_abs_resid_vs_pred": float(np.corrcoef(np.abs(res), pred)[0, 1])},
           "anomalies": {"n_test": int(len(res)), "n_flagged": int(flag.sum()), "pct": round(100 * flag.mean(), 2),
                         "by_severity": an.severity.value_counts().to_dict(), "by_direction": an.direction.value_counts().to_dict(),
                         "n_episodes": int(len(episodes)), "episode_classes": episodes.interpretation.value_counts().to_dict()}}
json.dump(summary, open(OUT + "summary.json", "w"), indent=1, default=str)
