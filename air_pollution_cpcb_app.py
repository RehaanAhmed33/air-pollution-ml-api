"""Air pollution research dashboard: latest CPCB data + historical ML replay.

Run: streamlit run air_pollution_cpcb_app.py

Models and anomaly files in final_project_results are NEVER retrained/modified.
An official data.gov.in API key is required for latest CPCB data.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from cpcb_client import (
    CPCBError, fetch_cpcb, haversine_distances, ist_now_naive,
    load_station_history, save_snapshot,
)

OUT = Path(os.getenv("AIR_PROJECT_RESULTS", r"C:\Users\TECH-GENIUSES\final_project_results"))
OUT.mkdir(parents=True, exist_ok=True)
CPCB_LOG = OUT / "cpcb_live_snapshots.csv"
STATIONS_KEYS = ["state", "city", "station"]

st.set_page_config(page_title="India Air Pollution Research Dashboard", page_icon="🌍", layout="wide")
st.title("🌍 India Air Pollution Research Dashboard")
st.caption("Official CPCB-backed latest reports • Saved Random Forest / XGBoost historical forecasts")


def get_secret_key():
    if os.environ.get("DATA_GOV_IN_API_KEY"):
        return os.environ["DATA_GOV_IN_API_KEY"]
    try:
        return st.secrets.get("DATA_GOV_IN_API_KEY", "")
    except (FileNotFoundError, Exception):
        return ""


@st.cache_data(show_spinner=False)
def load_historical_results():
    path = OUT / "test_predictions_final.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path, low_memory=False)
    required = {"site", "Latitude", "Longitude", "target_time", "actual", "predicted"}
    if not required.issubset(df.columns):
        raise ValueError("Saved RF predictions are missing columns: " + ", ".join(sorted(required-set(df.columns))))
    df["site"] = df["site"].astype(str)
    df["target_time"] = pd.to_datetime(df["target_time"], errors="coerce")
    for c in ["Latitude", "Longitude", "actual", "predicted"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if df["target_time"].isna().any() or df.duplicated(["site", "target_time"]).any():
        raise ValueError("Saved RF predictions contain invalid or duplicate site-hour rows.")

    flag_path = OUT / "flagged_observations_final.csv"
    df["anomaly_final"] = False
    if flag_path.exists():
        flags = pd.read_csv(flag_path, low_memory=False)
        flags["site"] = flags["site"].astype(str)
        flags["target_time"] = pd.to_datetime(flags["target_time"], errors="coerce")
        cols = ["site", "target_time"] + [c for c in ["assessment", "direction"] if c in flags.columns]
        if flags.duplicated(["site", "target_time"]).any():
            raise ValueError("Final anomaly flags contain duplicate site-hour records.")
        flag_data = flags[cols].rename(columns={"assessment": "final_assessment", "direction": "final_direction"})
        flag_data["new_flag"] = True
        df = df.merge(flag_data, on=["site", "target_time"], how="left", validate="one_to_one")
        df["anomaly_final"] = df["new_flag"].fillna(False).astype(bool)
        df.drop(columns="new_flag", inplace=True)

    xgb_path = OUT / "xgboost_test_predictions.csv"
    if xgb_path.exists():
        xgb = pd.read_csv(xgb_path)
        xgb["site"] = xgb["site"].astype(str)
        xgb["target_time"] = pd.to_datetime(xgb["target_time"], errors="coerce")
        if xgb.duplicated(["site", "target_time"]).any():
            raise ValueError("XGBoost saved predictions contain duplicate site-hour records.")
        if "xgb_predicted" in xgb.columns:
            df = df.merge(xgb[["site", "target_time", "xgb_predicted"]], on=["site", "target_time"], how="left", validate="one_to_one")

    return df.sort_values(["site", "target_time"]).reset_index(drop=True)


@st.cache_data(show_spinner=False)
def load_historical_readings():
    path = OUT / "validated_dataset.csv"
    if not path.exists():
        return None
    raw = pd.read_csv(path, usecols=["Latitude", "Longitude", "Datetime", "PM2_5_ugm3"])
    text = raw["Datetime"].astype("string").str.strip().str.replace(r"\.(?=\d{1,2}$)", ":", regex=True)
    parsed = pd.to_datetime(text, format="%d-%m-%Y %H:%M", errors="coerce")
    for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]:
        parsed = parsed.fillna(pd.to_datetime(text, format=fmt, errors="coerce"))
    raw["Datetime"] = parsed
    for c in ["Latitude", "Longitude"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce").round(4)
    raw["PM2_5_ugm3"] = pd.to_numeric(raw["PM2_5_ugm3"], errors="coerce")
    return raw


def metrics(actual, predicted):
    a = np.asarray(actual, dtype=float)
    p = np.asarray(predicted, dtype=float)
    valid = np.isfinite(a) & np.isfinite(p)
    a, p = a[valid], p[valid]
    if len(a) == 0:
        return None
    sse = float(np.sum((a-p)**2))
    sst = float(np.sum((a-a.mean())**2))
    return dict(n=int(len(a)), MAE=float(np.mean(np.abs(a-p))), RMSE=float(np.sqrt(np.mean((a-p)**2))), R2=float(1-sse/sst) if sst else float("nan"))


cpcb_tab, hist_tab, results_tab, about_tab = st.tabs([
    "📡 Latest CPCB Readings", "🕒 Historical Backtesting", "📊 Model & Pollution Analysis", "🔍 Project Integrity"
])

# ---------------------------------------------------------------------------
# CPCB LATEST DATA TAB
# ---------------------------------------------------------------------------
with cpcb_tab:
    st.header("Latest CPCB-backed station readings")
    st.write("Source: **Central Pollution Control Board via data.gov.in**. Values are the source's pollutant summaries, not necessarily raw one-hour observations.")
    st.markdown("[Get your data.gov.in API key](https://www.data.gov.in/help) · [Official dataset](https://www.data.gov.in/resource/real-time-air-quality-index-various-locations)")

    with st.form("fetch_cpcb_form"):
        key = st.text_input("Data.gov.in API key", value=get_secret_key(), type="password", help="This is your own API key; it is not written to a project file.")
        c1, c2 = st.columns(2)
        with c1:
            city = st.text_input("City", value="Hyderabad", help="Use the city name as registered on data.gov.in, for example Hyderabad or Delhi.")
        with c2:
            state = st.text_input("State (optional)", value="", help="For multi-word states, the API uses underscores; the app adjusts this automatically.")
        nationwide = st.checkbox("Search all India (necessary for nationwide nearest-station lookup)", value=False)
        fetched = st.form_submit_button("Fetch latest official CPCB reports", type="primary")

    if fetched:
        try:
            with st.spinner("Requesting latest reported data from data.gov.in..."):
                result, complete, pages = fetch_cpcb(key, city=city, state=state, nationwide=nationwide)
            st.session_state["cpcb_latest"] = result
            st.session_state["cpcb_complete"] = complete
            st.session_state["cpcb_fetched_at"] = str(ist_now_naive())
            st.session_state["cpcb_query"] = "All India" if nationwide else f"{city}, {state or 'any state'}"
            if not result.empty:
                saved_count = save_snapshot(result, CPCB_LOG)
                st.success(f"Fetched {len(result):,} pollutant records across {result[STATIONS_KEYS].drop_duplicates().shape[0]} stations. Saved {saved_count:,} distinct updates to local history.")
            else:
                st.warning("The API returned zero records. Try a different city spelling, remove the state filter, or check the API key.")
            if not complete:
                st.warning("The API response may be incomplete due to pagination or a service limitation. Nearest-station lookup may miss stations.")
        except CPCBError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error("Could not process the CPCB response. " + str(exc))

    if "cpcb_latest" in st.session_state and not st.session_state["cpcb_latest"].empty:
        full = st.session_state["cpcb_latest"].copy()
        st.caption(f"Fetched on: {st.session_state.get('cpcb_fetched_at')} IST | Query: {st.session_state.get('cpcb_query')} | Freshness depends on each pollutant's last_update timestamp")
        locations = full[STATIONS_KEYS+["latitude", "longitude"]].drop_duplicates(STATIONS_KEYS).reset_index(drop=True)
        labels = locations.apply(lambda r: f"{r['station']} — {r['city']}, {r['state'].replace('_',' ')}", axis=1).tolist()
        default_index = 0

        gps_mode = st.checkbox("Use coordinates to select the nearest station AMONG fetched stations", value=False)
        if gps_mode:
            col_lat, col_lon = st.columns(2)
            lat = col_lat.number_input("Latitude", value=17.3850, min_value=-90.0, max_value=90.0, format="%.5f")
            lon = col_lon.number_input("Longitude", value=78.4867, min_value=-180.0, max_value=180.0, format="%.5f")
            available = locations[locations["latitude"].notna() & locations["longitude"].notna()]
            if not available.empty:
                distances = haversine_distances(lat, lon, available)
                closest_idx = distances.idxmin()
                default_index = int(closest_idx)
                st.write(f"Nearest fetched station: **{labels[default_index]}**, approximately **{float(distances.loc[closest_idx]):.1f} km** away")
            else:
                st.warning("Station coordinates were not supplied by the API for the fetched records.")

        selected_label = st.selectbox("Choose CPCB monitoring station", labels, index=default_index)
        selected = locations.iloc[labels.index(selected_label)]
        mask = (
            full["state"].eq(selected["state"]) & full["city"].eq(selected["city"])
            & full["station"].eq(selected["station"])
        )
        station_records = full.loc[mask].copy().sort_values("pollutant_id")
        show_cols = ["pollutant_id", "pollutant_avg", "pollutant_min", "pollutant_max", "pollutant_unit", "last_update"]
        station_records = station_records[show_cols]

        if pd.notna(selected["latitude"]) and pd.notna(selected["longitude"]):
            st.map(pd.DataFrame({"lat": [float(selected["latitude"])], "lon": [float(selected["longitude"])]}))

        pm25_rows = station_records[station_records["pollutant_id"].str.upper().str.replace(" ", "", regex=False).isin(["PM2.5", "PM25", "PM2_5"])]
        if not pm25_rows.empty:
            pm25 = pm25_rows.iloc[-1]
            unit = pm25["pollutant_unit"] or "source unit (check provider)"
            if pd.notna(pm25["pollutant_avg"]):
                st.metric("Reported PM2.5 summary", f"{float(pm25['pollutant_avg']):.1f} {unit}")
            if pd.notna(pm25["last_update"]):
                age_hrs = (pd.Timestamp(ist_now_naive()) - pm25["last_update"]).total_seconds()/3600
                st.caption(f"PM2.5 source timestamp: {pm25['last_update']} (assumed IST)")
                if age_hrs > 3:
                    st.warning(f"PM2.5 report appears stale: approximately {age_hrs:.1f} hours old.")
        else:
            st.warning("No PM2.5 report was returned for this station. Do not treat missing values as zero.")

        st.subheader("Reported pollutant values")
        st.dataframe(station_records, use_container_width=True, hide_index=True)
        st.download_button(
            "Download selected station's CPCB reports (CSV)",
            station_records.to_csv(index=False).encode("utf-8"),
            file_name="cpcb_station_latest.csv", mime="text/csv"
        )

        st.subheader("Locally archived reports from the previous 6 hours")
        history = load_station_history(CPCB_LOG, selected["state"], selected["city"], selected["station"], hours=6)
        if history.empty:
            st.info("There are no archived CPCB reports in the previous six hours yet. Fetch again later to build a local record.")
        else:
            history["pollutant_avg"] = pd.to_numeric(history["pollutant_avg"], errors="coerce")
            history["last_update"] = pd.to_datetime(history["last_update"], errors="coerce")
            plts = sorted(history["pollutant_id"].dropna().unique())
            if plts:
                default_poll = plts.index("PM2.5") if "PM2.5" in plts else 0
                pollutant = st.selectbox("Pollutant history", plts, index=default_poll)
                series = history.loc[history["pollutant_id"].eq(pollutant), ["last_update", "pollutant_avg"]].dropna().drop_duplicates("last_update").set_index("last_update")
                if len(series) >= 2:
                    st.line_chart(series)
                else:
                    st.info("Only one distinct source update is archived so far. More refreshes over time are needed to form a trend.")
                st.dataframe(series.reset_index(), hide_index=True)
        st.info("These are API-reported pollutant summaries collected when you click Fetch. They are NOT guaranteed raw hourly concentrations; logging does not recreate missing historical hours.")

    st.warning("**Current-model limitation:** We cannot safely generate a new live RF/XGBoost prediction from this snapshot API alone. The models need exact pollutant/weather inputs and lags up to 168 hours, and the original RF feature transformation is not verified. Historical saved model results remain available in the next tab.")

# ---------------------------------------------------------------------------
# HISTORICAL SAVED FORECAST TAB
# ---------------------------------------------------------------------------
with hist_tab:
    st.header("Historical model backtesting")
    try:
        hist = load_historical_results()
    except Exception as exc:
        st.error(f"Could not load historical predictions: {exc}")
        hist = None
    if hist is None:
        st.warning(f"File missing: {OUT / 'test_predictions_final.csv'}. The live CPCB tab still works without historical files.")
    else:
        st.caption(f"{len(hist):,} saved held-out forecasts. This is prediction replay, NOT a new forecast based on the CPCB snapshots.")
        sites = hist[["site", "Latitude", "Longitude"]].drop_duplicates("site").sort_values("site")
        options = sites["site"].tolist()
        chosen_site = st.selectbox("Historical model site", options)
        site_frame = hist.loc[hist["site"].eq(chosen_site)].copy()
        site_frame["date"] = site_frame["target_time"].dt.date
        chosen_date = st.selectbox("Historical test date", sorted(site_frame["date"].unique()))
        day = site_frame.loc[site_frame["date"].eq(chosen_date)]
        chosen_time = st.selectbox("Forecast target hour", day["target_time"].tolist(), format_func=lambda t:t.strftime("%H:%M"))
        row = day.loc[day["target_time"].eq(chosen_time)].iloc[0]
        c1, c2 = st.columns(2)
        c1.metric("Saved Random Forest prediction", f"{float(row['predicted']):.2f} µg/m³")
        if "xgb_predicted" in row.index and pd.notna(row["xgb_predicted"]):
            c2.metric("Saved XGBoost prediction", f"{float(row['xgb_predicted']):.2f} µg/m³")
        else:
            c2.info("No saved XGBoost prediction for this hour.")

        if st.checkbox("Reveal historical actual reading, errors and anomaly"):
            st.metric("Actual historical PM2.5", f"{float(row['actual']):.2f} µg/m³")
            st.metric("RF absolute error", f"{abs(float(row['actual']-row['predicted'])):.2f} µg/m³")
            if row["anomaly_final"]:
                st.error("Final residual-based anomaly flag: YES")
                if "final_direction" in row:
                    st.write("Direction:", row["final_direction"])
                if "final_assessment" in row:
                    st.write("Assessment:", row["final_assessment"])
            else:
                st.success("No final anomaly was flagged for this hour.")

        st.subheader("Previous six hours of actual historical readings")
        try:
            source = load_historical_readings()
        except Exception as exc:
            source = None
            st.warning(f"Could not load historical source: {exc}")
        if source is None:
            st.info("validated_dataset.csv is unavailable; showing earlier test records where possible.")
            past = site_frame[(site_frame["target_time"] >= chosen_time-pd.Timedelta(hours=6)) & (site_frame["target_time"] < chosen_time)]
            chart = past.set_index("target_time")["actual"]
        else:
            xy = sites.loc[sites["site"].eq(chosen_site)].iloc[0]
            past = source.loc[
                source["Latitude"].eq(round(float(xy["Latitude"]),4))
                & source["Longitude"].eq(round(float(xy["Longitude"]),4))
                & source["Datetime"].ge(chosen_time-pd.Timedelta(hours=6))
                & source["Datetime"].lt(chosen_time)
            ].sort_values("Datetime")
            chart = past.set_index("Datetime")["PM2_5_ugm3"]
        if not chart.empty:
            st.line_chart(chart)
            st.dataframe(chart.reset_index(), hide_index=True)
        else:
            st.info("No preceding six-hour records exist for this station and timestamp.")
        st.caption("The forecast is saved from the previous test run; the six-hour chart is for explanation. Original models may use historical features extending back 168 hours.")

# ---------------------------------------------------------------------------
# MODEL INSIGHTS TAB
# ---------------------------------------------------------------------------
with results_tab:
    st.header("Existing ML results (no retraining)")
    comparison = OUT / "model_comparison_advanced.csv"
    if comparison.exists():
        st.subheader("Random Forest versus XGBoost")
        st.dataframe(pd.read_csv(comparison).round(4), hide_index=True)
        st.caption("Original RF and new XGBoost feature-engineering definitions were not independently verified as identical.")
    for title, filename in [
        ("XGBoost SHAP importance", "shap_feature_importance.png"),
        ("K-Means pollution patterns", "kmeans_pollution_patterns.png"),
        ("Model errors", "advanced_model_comparison.png")
    ]:
        file = OUT / filename
        if file.exists():
            st.subheader(title)
            st.image(str(file))
    flags_file = OUT / "flagged_observations_final.csv"
    if flags_file.exists():
        st.metric("Saved final anomaly flags", len(pd.read_csv(flags_file, usecols=["target_time"])))
    st.info("SHAP applies to the saved XGBoost model; it is not proof of physical pollution causes. K-Means clusters are exploratory.")

# ---------------------------------------------------------------------------
# RESEARCH SCOPE AND TRUST TAB
# ---------------------------------------------------------------------------
with about_tab:
    st.header("Source validity and project limitations")
    st.markdown("""
    **Current CPCB feed**: latest station/pollutant summaries via the government
    Open Data API. Source time and pollutant units are shown where available.
    It is not an arbitrary six-hour raw-data archive.

    **2025 research model**: saved held-out predictions from the original
    Random Forest and XGBoost models. They are not automatically transferable
    to new CPCB stations or current readings.

    **Why no new current forecast yet?** The original models need exact 32
    features, including pollutant/weather measurements, hour-specific time
    features and lag/rolling history up to 168 hours. The government AQI summary
    feed alone doesn't establish these inputs in compatible units and
    sampling intervals. We do not fabricate unavailable history.

    **Anomaly detection**: uses saved 2025 final flags and does not flag or
    certify new live CPCB measurements.

    **Target users**: government and academic environmental research; the app
    is a research prototype, not an official alert or statutory monitor.
    """)
    audit = OUT / "project_integrity_report.json"
    if audit.exists():
        st.subheader("Existing integrity audit")
        import json
        st.json(json.loads(audit.read_text(encoding="utf-8")))
    st.code(str(OUT))
    st.markdown("Official resource: https://www.data.gov.in/resource/real-time-air-quality-index-various-locations")
