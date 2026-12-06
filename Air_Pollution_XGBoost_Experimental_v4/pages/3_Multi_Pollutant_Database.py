
import hashlib
import io
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import streamlit as st


# Database lives inside the project, not in a laptop-specific folder.
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "air_pollution_monitoring.db"

REQUIRED = [
    "country", "state", "city", "station", "last_update",
    "latitude", "longitude", "pollutant_id",
    "pollutant_min", "pollutant_max", "pollutant_avg"
]


def connect():
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.execute("PRAGMA foreign_keys = ON")
    return con


def initialize(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_hash TEXT NOT NULL UNIQUE,
        filename TEXT NOT NULL,
        imported_at TEXT NOT NULL,
        row_count INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS stations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        country TEXT NOT NULL,
        state TEXT NOT NULL,
        city TEXT NOT NULL,
        name TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        UNIQUE(country, state, city, name)
    );

    CREATE TABLE IF NOT EXISTS readings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_id INTEGER NOT NULL,
        station_id INTEGER NOT NULL,
        source_time TEXT NOT NULL,
        pollutant TEXT NOT NULL,
        raw_min TEXT,
        raw_max TEXT,
        raw_avg TEXT,
        avg_numeric REAL,
        reported_unit TEXT,
        averaging_period TEXT,
        FOREIGN KEY(snapshot_id) REFERENCES snapshots(id),
        FOREIGN KEY(station_id) REFERENCES stations(id),
        UNIQUE(snapshot_id, station_id, source_time, pollutant)
    );

    CREATE INDEX IF NOT EXISTS ix_readings_station_time
    ON readings(station_id, source_time);
    """)
    con.commit()


def number(value):
    value = str(value).strip()
    if value.lower() in ("", "na", "nan", "null", "none", "-", "--"):
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except ValueError:
        return None


def import_csv(con, contents, filename):
    if len(contents) > 25 * 1024 * 1024:
        raise ValueError("CSV exceeds the 25 MB import limit.")

    digest = hashlib.sha256(contents).hexdigest()

    old = con.execute(
        "SELECT id FROM snapshots WHERE file_hash = ?",
        (digest,)
    ).fetchone()

    if old:
        return False, 0, "This exact CSV was already imported."

    df = pd.read_csv(
        io.BytesIO(contents),
        dtype=str,
        keep_default_na=False
    )
    df.columns = [c.strip() for c in df.columns]

    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError("Missing CSV columns: " + ", ".join(missing))

    saved = 0
    skipped = 0

    with con:
        cur = con.execute(
            """INSERT INTO snapshots
               (file_hash, filename, imported_at, row_count)
               VALUES (?, ?, ?, ?)""",
            (
                digest,
                filename,
                datetime.now(timezone.utc).isoformat(),
                len(df)
            )
        )
        snapshot_id = cur.lastrowid

        for _, r in df.iterrows():
            country = str(r["country"]).strip()
            state = str(r["state"]).strip()
            city = str(r["city"]).strip()
            station = str(r["station"]).strip()
            pollutant = str(r["pollutant_id"]).strip().upper()

            if pollutant == "OZONE":
                pollutant = "O3"

            stamp = pd.to_datetime(
                str(r["last_update"]).strip(),
                format="%d-%m-%Y %H:%M:%S",
                errors="coerce"
            )

            if (
                not country or not state or not city
                or not station or not pollutant
                or pd.isna(stamp)
            ):
                skipped += 1
                continue

            source_time = stamp.strftime("%Y-%m-%d %H:%M:%S")

            lat = number(r["latitude"])
            lon = number(r["longitude"])

            if (
                lat is None or lon is None
                or not (-90 <= lat <= 90)
                or not (-180 <= lon <= 180)
            ):
                lat, lon = None, None

            con.execute(
                """INSERT OR IGNORE INTO stations
                   (country, state, city, name, latitude, longitude)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (country, state, city, station, lat, lon)
            )

            station_id = con.execute(
                """SELECT id FROM stations
                   WHERE country=? AND state=? AND city=? AND name=?""",
                (country, state, city, station)
            ).fetchone()[0]

            if lat is not None:
                con.execute(
                    """UPDATE stations
                       SET latitude = COALESCE(latitude, ?),
                           longitude = COALESCE(longitude, ?)
                       WHERE id = ?""",
                    (lat, lon, station_id)
                )

            raw_min = str(r["pollutant_min"]).strip()
            raw_max = str(r["pollutant_max"]).strip()
            raw_avg = str(r["pollutant_avg"]).strip()

            cur = con.execute(
                """INSERT OR IGNORE INTO readings
                   (snapshot_id, station_id, source_time, pollutant,
                    raw_min, raw_max, raw_avg, avg_numeric,
                    reported_unit, averaging_period)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)""",
                (
                    snapshot_id, station_id, source_time, pollutant,
                    raw_min, raw_max, raw_avg, number(raw_avg)
                )
            )

            saved += cur.rowcount

    return True, saved, f"Skipped {skipped} invalid rows."


# ---------------- STREAMLIT PAGE ----------------

st.title("Multi-Pollutant Monitoring Database")

st.caption(
    "Government CSV snapshots | Station observations | "
    "Source transparency | No unsupported ML forecasts"
)

st.warning(
    "The government CSV has no confirmed concentration-unit or "
    "averaging-period columns. Values shown below are RAW reported "
    "values, not verified concentrations in µg/m³."
)

con = connect()
initialize(con)

st.subheader("1. Import government data")

uploaded = st.file_uploader(
    "Upload official CPCB / OGD India CSV",
    type=["csv"]
)

if uploaded is not None:
    if st.button("Save CSV to database", type="primary"):
        try:
            added, count, message = import_csv(
                con, uploaded.getvalue(), uploaded.name
            )
            if added:
                st.success(
                    f"Imported {count:,} pollutant records. {message}"
                )
            else:
                st.info(message)
        except Exception as e:
            st.error(f"Import failed: {e}")

st.caption(f"Local database: {DB_PATH}")

snapshots = pd.read_sql_query(
    """SELECT id, filename, imported_at, row_count
       FROM snapshots ORDER BY id DESC""",
    con
)

if snapshots.empty:
    st.info("Upload a government CSV to begin.")
    con.close()
    st.stop()

st.subheader("2. Choose an imported snapshot")

snapshot_id = st.selectbox(
    "Snapshot",
    snapshots["id"].tolist(),
    format_func=lambda x: (
        f"Import #{x} — "
        f"{snapshots.loc[snapshots.id == x, 'filename'].iloc[0]}"
    )
)

stations = pd.read_sql_query(
    """SELECT
           s.id, s.name AS station, s.city, s.state,
           s.latitude, s.longitude,
           COUNT(r.id) AS pollutant_fields,
           SUM(CASE WHEN r.avg_numeric IS NOT NULL
                    THEN 1 ELSE 0 END) AS numeric_averages
       FROM readings r
       JOIN stations s ON r.station_id = s.id
       WHERE r.snapshot_id = ?
       GROUP BY s.id, s.name, s.city, s.state,
                s.latitude, s.longitude
       ORDER BY s.state, s.city, s.name""",
    con,
    params=(int(snapshot_id),)
)

if stations.empty:
    st.warning("No valid station records were found.")
    con.close()
    st.stop()

states = sorted(stations["state"].unique().tolist())
default_state = states.index("Telangana") if "Telangana" in states else 0

state = st.selectbox(
    "State", states, index=default_state
)

filtered = stations[stations["state"] == state]

cities = sorted(filtered["city"].unique().tolist())
default_city = cities.index("Hyderabad") if "Hyderabad" in cities else 0

city = st.selectbox(
    "City", cities, index=default_city
)

filtered = filtered[filtered["city"] == city].copy()

a, b, c = st.columns(3)
a.metric("Stations", len(filtered))
b.metric("Pollutant fields", int(filtered["pollutant_fields"].sum()))
c.metric("Numeric averages", int(filtered["numeric_averages"].sum()))

st.subheader("3. Monitoring stations")

st.dataframe(
    filtered[
        ["station", "latitude", "longitude",
         "pollutant_fields", "numeric_averages"]
    ],
    hide_index=True,
    width="stretch"
)

station_ids = filtered["id"].astype(int).tolist()
names = dict(zip(
    filtered["id"].astype(int),
    filtered["station"]
))

chosen_id = st.selectbox(
    "Inspect a station",
    station_ids,
    format_func=lambda x: names[x]
)

readings = pd.read_sql_query(
    """SELECT
           pollutant AS Pollutant,
           raw_min AS Minimum,
           raw_max AS Maximum,
           raw_avg AS Average,
           source_time AS Source_timestamp,
           CASE WHEN avg_numeric IS NULL
                THEN 'Missing or non-numeric'
                ELSE 'Numeric raw value'
           END AS Status
       FROM readings
       WHERE snapshot_id = ? AND station_id = ?
       ORDER BY pollutant""",
    con,
    params=(int(snapshot_id), int(chosen_id))
)

st.subheader("4. Station pollutant readings")
st.dataframe(readings, hide_index=True, width="stretch")

st.info(
    "The original export does not establish units or hourly "
    "averaging. These readings cannot automatically be used "
    "as inputs to the trained XGBoost model."
)

st.subheader("5. Compare stations for one pollutant")

pollutants = pd.read_sql_query(
    """SELECT DISTINCT pollutant
       FROM readings WHERE snapshot_id = ?
       ORDER BY pollutant""",
    con,
    params=(int(snapshot_id),)
)["pollutant"].tolist()

selected_pollutant = st.selectbox("Pollutant", pollutants)

comparison = pd.read_sql_query(
    """SELECT s.name AS Station, r.avg_numeric AS Raw_average
       FROM readings r
       JOIN stations s ON r.station_id = s.id
       WHERE r.snapshot_id = ?
         AND s.state = ?
         AND s.city = ?
         AND r.pollutant = ?
         AND r.avg_numeric IS NOT NULL
       ORDER BY r.avg_numeric DESC""",
    con,
    params=(
        int(snapshot_id), state, city, selected_pollutant
    )
)

if not comparison.empty:
    st.bar_chart(
        comparison.set_index("Station")["Raw_average"]
    )
    st.caption(
        "Raw reported averages of the same pollutant. "
        "The source has not verified concentration units."
    )
else:
    st.warning("No numeric values for this pollutant.")

st.subheader("6. Archived snapshots")

history = pd.read_sql_query(
    """SELECT DISTINCT r.source_time, r.avg_numeric,
                      sp.imported_at
       FROM readings r
       JOIN snapshots sp ON r.snapshot_id = sp.id
       WHERE r.station_id = ?
         AND r.pollutant = ?
         AND r.avg_numeric IS NOT NULL
       ORDER BY r.source_time, sp.imported_at DESC""",
    con,
    params=(int(chosen_id), selected_pollutant)
)

history = history.drop_duplicates("source_time")

st.metric("Distinct source timestamps", len(history))

if not history.empty:
    st.dataframe(history, hide_index=True, width="stretch")

st.warning(
    "An archive of CSV snapshots is NOT automatically a verified "
    "hourly sensor time series. Even 168 snapshots would not be "
    "sufficient for live forecasting without source, averaging, "
    "unit and continuity validation."
)

con.close()
