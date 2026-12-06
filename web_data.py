"""Data access for the web dashboard (new module; no existing file is changed).

Everything here is READ-ONLY except the research-note CRUD, which reuses the
existing station_notes_db functions. Government readings are returned with
their limitations; nothing is interpolated, invented or relabelled.

Units/averaging periods are NOT recorded by the CSV importer (reported_unit and
averaging_period are NULL), so every government value is returned with
unit_recorded=False.
"""
from __future__ import annotations

import math
import os
from contextlib import contextmanager
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from government_rules import PRIORITY_AREAS, possible_indicators, inside_india_box

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
# ANOMALY_DIR = ROOT / 'anomaly_review'
# EPISODES_CSV = ANOMALY_DIR / 'anomaly_episode_review.csv'
# FLAGGED_CSV = ANOMALY_DIR / 'flagged_observations_recalibrated.csv'
ANOMALY_DIR = ROOT / 'anomaly_review'
ARTIFACT_DIR = ROOT / 'ml_artifacts'

EPISODES_CSV = ARTIFACT_DIR / 'anomaly_episodes_final.csv'
FLAGGED_CSV = ARTIFACT_DIR / 'flagged_observations_final.csv'
FREQ = {'daily': 'D', 'weekly': 'W-MON', 'monthly': 'MS'}
MAX_COMPARE = 8


# ---------- generic helpers -------------------------------------------------

def plain(value):
    """Convert numpy/pandas/datetime values into JSON-safe Python values."""
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if hasattr(value, 'item') and not isinstance(value, (str, bytes)):
        try:
            value = value.item()
        except (ValueError, AttributeError):
            pass
    try:
        if pd.isna(value) is True:
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (bool, int, str)) or value is None:
        return value
    if hasattr(value, 'isoformat'):
        return value.isoformat()
    return str(value)


def frame_records(df: pd.DataFrame) -> list[dict]:
    if df is None or df.empty:
        return []
    return plain(df.to_dict(orient='records'))


def parse_datetime(text: str | None, end_of_day: bool = False):
    if not text:
        return None
    try:
        if len(text) == 10:
            stamp = datetime.fromisoformat(text)
            return stamp.replace(hour=23, minute=59, second=59) if end_of_day else stamp
        return datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(f'Invalid date "{text}". Use YYYY-MM-DD.') from None


def public_demo_enabled() -> bool:
    """This public-only release always uses the bundled read-only archive.

    The private MySQL edition remains on the government-final-v5.3 branch.
    An inherited Render environment variable cannot switch this public release
    to MySQL.
    """
    return True


@contextmanager
def database():
    """Use immutable bundled archive in public mode; leave local MySQL code available."""
    if public_demo_enabled():
        import sqlite3
        db_file = ROOT / 'migration' / 'legacy_sqlite_backup.db'
        if not db_file.is_file():
            raise RuntimeError('The bundled archived station snapshot is missing.')
        # Open for read-only access. No writeable database service is needed.
        con = sqlite3.connect(db_file.as_uri() + '?mode=ro', uri=True, check_same_thread=False)
        con.row_factory = sqlite3.Row
        try:
            yield con
        finally:
            con.close()
        return

    from mysql_store import connect
    try:
        con = connect()
    except (RuntimeError, ValueError):
        raise
    except Exception as exc:
        raise RuntimeError(f'MySQL connection failed ({type(exc).__name__}). '
                           'Check that the server is running and MYSQL_* variables are set.') from None
    try:
        yield con
    finally:
        con.close()


def query(con, sql, params=()):
    """Parameterized select; translate MySQL markers for bundled read-only SQLite."""
    import sqlite3
    if isinstance(con, sqlite3.Connection):
        try:
            # Original SQL uses MySQL %s bind markers.
            # SQLite needs ? parameters and a single-character LIKE escape.
            statement = sql.replace('%s', '?').replace("ESCAPE '\\\\'", "ESCAPE '\\'")
            cursor = con.execute(statement, tuple(params))
            try:
                return [dict(row) for row in cursor.fetchall()]
            finally:
                cursor.close()
        except sqlite3.Error as exc:
            raise RuntimeError(f'Bundled station archive query failed ({type(exc).__name__}).') from None

    from mysql_store import fetch_all
    try:
        return fetch_all(con, sql, params)
    except Exception as exc:
        raise RuntimeError(f'MySQL query failed ({type(exc).__name__}). '
                           'Run migrate_sqlite_to_mysql.py if the tables are missing.') from None


# ---------- database overview and stations ----------------------------------

def db_status() -> dict:
    try:
        with database() as con:
            counts = {}
            tables = ('stations', 'readings', 'snapshots') if public_demo_enabled() else (
                'stations', 'readings', 'snapshots', 'research_notes')
            for table in tables:
                counts[table] = int(query(con, f'SELECT COUNT(*) AS n FROM {table}')[0]['n'])
            if public_demo_enabled():
                counts['research_notes'] = 0
        return {'connected': True, 'database': (
                    'Bundled read-only station snapshot' if public_demo_enabled()
                    else os.environ.get('MYSQL_DATABASE', 'air_pollution_monitoring')),
                'mode': 'public-read-only' if public_demo_enabled() else 'mysql',
                'counts': counts}
    except (RuntimeError, ValueError) as exc:
        return {'connected': False, 'error': str(exc)}


def dataset_summary() -> dict:
    with database() as con:
        totals = query(con, '''SELECT COUNT(*) AS readings, COUNT(DISTINCT station_id) AS stations_with_readings,
            COUNT(DISTINCT pollutant) AS pollutants, MIN(source_time) AS earliest, MAX(source_time) AS latest
            FROM readings''')[0]
        station_row = query(con, '''SELECT COUNT(*) AS total,
            SUM(CASE WHEN latitude IS NOT NULL AND longitude IS NOT NULL THEN 1 ELSE 0 END) AS with_coordinates
            FROM stations''')[0]
        pollutants = query(con, '''SELECT pollutant, COUNT(*) AS readings, AVG(avg_numeric) AS mean_value
            FROM readings GROUP BY pollutant ORDER BY readings DESC''')
        snapshots = query(con, 'SELECT id, filename, imported_at, row_count FROM snapshots ORDER BY id DESC')
    return plain({
        'totals': totals,
        'stations': {'total': int(station_row['total'] or 0),
                     'with_coordinates': int(station_row['with_coordinates'] or 0)},
        'pollutants': frame_records(pd.DataFrame(pollutants)),
        'snapshots': frame_records(pd.DataFrame(snapshots)),
        'unit_recorded': False,
        'source_note': 'Government CPCB-style CSV snapshot. Units and averaging periods were not recorded at import; values are not verified sensor measurements.',
    })


def station_catalog(con) -> list[dict]:
    stations = pd.DataFrame(query(con, '''SELECT id, country, state, city, name, latitude, longitude
        FROM stations ORDER BY state, city, name'''))
    stats = pd.DataFrame(query(con, '''SELECT station_id, pollutant, COUNT(avg_numeric) AS n,
        AVG(avg_numeric) AS mean_value, MIN(source_time) AS earliest, MAX(source_time) AS latest
        FROM readings GROUP BY station_id, pollutant'''))
    per_station: dict[int, dict] = {}
    if not stats.empty:
        for row in stats.itertuples(index=False):
            per_station.setdefault(int(row.station_id), {})[row.pollutant] = {
                'n': int(row.n), 'mean': row.mean_value, 'earliest': row.earliest, 'latest': row.latest}
    output = []
    if stations.empty:
        return output
    for row in stations.itertuples(index=False):
        sid = int(row.id)
        lat, lon = row.latitude, row.longitude
        has_coords = lat is not None and not pd.isna(lat) and lon is not None and not pd.isna(lon)
        output.append({
            'id': sid, 'country': row.country, 'state': row.state, 'city': row.city, 'name': row.name,
            'latitude': float(lat) if has_coords else None,
            'longitude': float(lon) if has_coords else None,
            'has_coordinates': bool(has_coords),
            'pollutants': plain(per_station.get(sid, {})),
        })
    return output


def station_options(con) -> list[dict]:
    rows = query(con, 'SELECT id, name, city, state FROM stations ORDER BY state, city, name')
    return plain(rows)


def station_readings(con, station_id: int, pollutant: str | None = None,
                     start: str | None = None, end: str | None = None, limit: int = 5000) -> list[dict]:
    sql = ['SELECT source_time, pollutant, raw_min, raw_max, raw_avg, avg_numeric, reported_unit, averaging_period '
           'FROM readings WHERE station_id=%s']
    params: list = [int(station_id)]
    if pollutant:
        sql.append('AND pollutant=%s')
        params.append(pollutant)
    start_dt, end_dt = parse_datetime(start), parse_datetime(end, end_of_day=True)
    if start_dt:
        sql.append('AND source_time>=%s')
        params.append(start_dt)
    if end_dt:
        sql.append('AND source_time<=%s')
        params.append(end_dt)
    sql.append('ORDER BY source_time LIMIT %s')
    params.append(max(1, min(int(limit), 20000)))
    return query(con, ' '.join(sql), params)


def aggregate_readings(rows: list[dict], granularity: str) -> dict:
    """Aggregate only where the data supports it. Never fills gaps."""
    frame = pd.DataFrame(rows)
    if frame.empty or 'avg_numeric' not in frame:
        return {'granularity': granularity, 'supported': False, 'points': [],
                'reason': 'No readings match these filters.'}
    frame = frame.dropna(subset=['avg_numeric']).copy()
    frame['source_time'] = pd.to_datetime(frame['source_time'])
    if frame.empty:
        return {'granularity': granularity, 'supported': False, 'points': [],
                'reason': 'Readings exist, but none has a numeric value.'}
    if granularity == 'raw':
        points = frame.rename(columns={'source_time': 'period'})[['period', 'pollutant', 'avg_numeric']]
        points = points.rename(columns={'avg_numeric': 'value'})
        return {'granularity': 'raw', 'supported': True, 'points': frame_records(points),
                'reason': None, 'distinct_timestamps': int(frame['source_time'].nunique())}
    distinct = int(frame['source_time'].nunique())
    if distinct < 2:
        return {'granularity': granularity, 'supported': False, 'points': [],
                'distinct_timestamps': distinct,
                'reason': f'Only {distinct} source timestamp is available for this station, so '
                          f'{granularity} aggregation would not be meaningful. Showing raw values instead.'}
    grouped = (frame.groupby(['pollutant', pd.Grouper(key='source_time', freq=FREQ[granularity])])['avg_numeric']
               .agg(['mean', 'min', 'max', 'count']).reset_index())
    grouped = grouped[grouped['count'] > 0].rename(columns={'source_time': 'period', 'mean': 'value'})
    return {'granularity': granularity, 'supported': True, 'points': frame_records(grouped),
            'reason': None, 'distinct_timestamps': distinct}


def compare_stations(con, station_ids: list[int], pollutant: str) -> list[dict]:
    ids = [int(s) for s in station_ids][:MAX_COMPARE]
    if not ids:
        raise ValueError('Choose at least one station.')
    marks = ','.join(['%s'] * len(ids))
    rows = query(con, f'''SELECT r.station_id, s.name, s.city, s.state,
        COUNT(r.avg_numeric) AS n, AVG(r.avg_numeric) AS mean_value,
        MIN(r.avg_numeric) AS min_value, MAX(r.avg_numeric) AS max_value, MAX(r.source_time) AS latest
        FROM readings r JOIN stations s ON s.id=r.station_id
        WHERE r.pollutant=%s AND r.station_id IN ({marks})
        GROUP BY r.station_id, s.name, s.city, s.state''', (pollutant, *ids))
    frame = pd.DataFrame(rows)
    if frame.empty:
        return []
    frame['unit_recorded'] = False
    return frame_records(frame.sort_values('mean_value', ascending=False))


def readings_csv(con, station_id, pollutant=None, start=None, end=None) -> str:
    rows = station_readings(con, station_id, pollutant, start, end, limit=20000)
    frame = pd.DataFrame(rows)
    if frame.empty:
        frame = pd.DataFrame(columns=['source_time', 'pollutant', 'raw_min', 'raw_max', 'raw_avg',
                                      'avg_numeric', 'reported_unit', 'averaging_period'])
    frame.insert(0, 'note', 'Government snapshot value; unit and averaging period not recorded at import')
    return frame.to_csv(index=False)


def summary_csv(con) -> str:
    rows = []
    for st in station_catalog(con):
        if not st['pollutants']:
            rows.append({'station_id': st['id'], 'station': st['name'], 'city': st['city'], 'state': st['state'],
                         'latitude': st['latitude'], 'longitude': st['longitude'], 'pollutant': None,
                         'readings': 0, 'mean_value': None, 'earliest': None, 'latest': None})
        for pol, stat in st['pollutants'].items():
            rows.append({'station_id': st['id'], 'station': st['name'], 'city': st['city'], 'state': st['state'],
                         'latitude': st['latitude'], 'longitude': st['longitude'], 'pollutant': pol,
                         'readings': stat['n'], 'mean_value': stat['mean'],
                         'earliest': stat['earliest'], 'latest': stat['latest']})
    frame = pd.DataFrame(rows)
    frame.insert(0, 'note', 'Government snapshot summary; units not recorded at import')
    return frame.to_csv(index=False)


# ---------- anomaly review (existing research files, read-only) -------------

def _mtime(path: Path):
    return path.stat().st_mtime if path.exists() else None


@lru_cache(maxsize=4)
def _read_csv_cached(path_text: str, mtime):
    return pd.read_csv(path_text)


# def _episodes() -> pd.DataFrame:
#     if not EPISODES_CSV.exists():
#         raise FileNotFoundError('anomaly_review/anomaly_episode_review.csv is missing from the project.')
#     return _read_csv_cached(str(EPISODES_CSV), _mtime(EPISODES_CSV)).copy()

def _episodes() -> pd.DataFrame:
    if not EPISODES_CSV.exists():
        raise FileNotFoundError('ml_artifacts/anomaly_episodes_final.csv is missing.')

    episodes = _read_csv_cached(
        str(EPISODES_CSV), _mtime(EPISODES_CSV)
    ).copy()

    if 'episode_assessment' not in episodes.columns and 'assessment' in episodes.columns:
        episodes = episodes.rename(
            columns={'assessment': 'episode_assessment'}
        )

    return episodes


def _observations() -> pd.DataFrame:
    if not FLAGGED_CSV.exists():
        raise FileNotFoundError('anomaly_review/flagged_observations_recalibrated.csv is missing from the project.')
    return _read_csv_cached(str(FLAGGED_CSV), _mtime(FLAGGED_CSV)).copy()


def _split_site(site) -> tuple:
    try:
        lat_text, lon_text = str(site).split('_', 1)
        return float(lat_text), float(lon_text)
    except (ValueError, TypeError):
        return None, None


def anomaly_summary() -> dict:
    episodes = _episodes()
    obs = _observations()
    flagged = obs[obs['anomaly_new'].astype(str).str.lower() == 'true'] if 'anomaly_new' in obs else obs
    return plain({
        'flagged_observations': int(len(flagged)),
        'episodes': int(len(episodes)),
        'sites': int(obs['site'].nunique()) if 'site' in obs else None,
        'by_direction': episodes['direction'].value_counts().to_dict() if 'direction' in episodes else {},
        'by_assessment': episodes['episode_assessment'].value_counts().to_dict()
                         if 'episode_assessment' in episodes else {},
        'status_note': 'Candidate flags for human review, not confirmed pollution events. '
                       'Source: recalibrated historical test-set analysis (2025-06-01 to 2025-11-26).',
    })


def list_anomalies(direction=None, assessment=None, query_text=None, limit=500) -> dict:
    episodes = _episodes()
    total = len(episodes)
    if direction:
        episodes = episodes[episodes['direction'].astype(str).str.lower() == direction.lower()]
    if assessment:
        episodes = episodes[episodes['episode_assessment'].astype(str) == assessment]
    if query_text:
        needle = query_text.lower()
        mask = (episodes['site'].astype(str).str.lower().str.contains(needle, regex=False)
                | episodes['episode_id'].astype(str).str.contains(needle, regex=False)
                | episodes['episode_assessment'].astype(str).str.lower().str.contains(needle, regex=False))
        episodes = episodes[mask]
    coords = episodes['site'].map(_split_site)
    episodes = episodes.assign(latitude=coords.map(lambda c: c[0]), longitude=coords.map(lambda c: c[1]))
    return {'total': total, 'matched': int(len(episodes)),
            'episodes': frame_records(episodes.head(limit))}


def anomaly_detail(episode_id: int) -> dict:
    episodes = _episodes()
    match = episodes[episodes['episode_id'].astype(int) == int(episode_id)]
    if match.empty:
        raise LookupError(f'Episode {episode_id} was not found.')
    obs = _observations()
    columns = ['Datetime', 'target_time', 'actual', 'predicted', 'absolute_error', 'direction',
               'assessment', 'supporting_evidence', 'pollutant_support', 'rain_support',
               'regional_support', 'anomaly_new']
    scoped = obs[obs['episode_id'].astype(int) == int(episode_id)] if 'episode_id' in obs else obs.iloc[0:0]
    scoped = scoped[[c for c in columns if c in scoped.columns]].sort_values(
        'target_time' if 'target_time' in scoped.columns else scoped.columns[0])
    lat, lon = _split_site(match.iloc[0]['site'])
    return plain({'episode': frame_records(match)[0], 'latitude': lat, 'longitude': lon,
                  'observations': frame_records(scoped)})


# ---------- Government priorities and exploratory pollutant-source patterns ----

def priority_areas() -> dict:
    """Fixed project-selected urban areas; no population density claims."""
    return {
        'areas': [dict(area) for area in PRIORITY_AREAS],
        'definition': ('Curated priority urban areas chosen for demonstration, not a '
                       'population-density ranking or verified list of the most crowded places.'),
        'coverage_note': 'This list is not a population-density dataset.',
    }


def source_pattern_assessment(values: dict, weather: dict | None = None) -> dict:
    """Noncausal screening rules for modelled concentrations, never official standards."""
    vals = {key: values.get(key) for key in ('PM2.5','PM10','CO','NO₂','SO₂','O₃','Dust')}
    weather = weather or {}
    meta = {
        'wind_speed_kmh': weather.get('Wind_Speed_10m_kmh'),
        'precipitation_mm': weather.get('Precipitation_mm'),
        # Only use solar radiation when the provider supplies it with verified units.
        'shortwave_radiation_wm2': weather.get('Shortwave_Radiation_Wm2'),
    }
    return {
        'indicators': possible_indicators(vals, meta),
        'source': 'Open-Meteo/CAMS modelled single-hour pollutant estimates',
        'method': 'Project-defined exploratory screening rules; not an emission-source attribution model',
        'disclaimer': ('Possible indicators, not confirmed causes. The data are modelled, '
                       'not on-site government sensor readings. Thresholds are not official CPCB categories.'),
    }


# ---------- live modelled data (existing services, unchanged) ---------------

def live_air(lat: float, lon: float) -> dict:
    from simple_location_service import get_air_quality, unusual_hourly_changes
    result = get_air_quality(lat, lon)
    changes, threshold = unusual_hourly_changes(result['past'])
    trend = []
    if not changes.empty:
        trend = frame_records(changes.tail(48)[['time', 'change', 'direction', 'unusual']])
    return plain({
        'source': result['source'],
        'source_type': 'Modelled (Open-Meteo / CAMS). Not a CPCB station measurement.',
        'current_time': result['current_time'],
        'provider_next_hour': result['next_hour'],
        'values': result['values'],
        'provider_next_hour_pm25': result.get('next_pm25'),
        'provider_forecast_note': 'Provider forecast, not our XGBoost prediction.',
        'trend': trend,
        'trend_threshold': threshold,
        'hourly_modelled': result.get('hourly_modelled', {}),
        'historical_source_note': (
            'Past 72 hours of Open-Meteo / CAMS modelled concentrations, '
            'not CPCB station measurements. Only available provider timestamps are plotted.'
        ),
        'units': 'µg/m³',
    })


def live_weather(lat: float, lon: float) -> dict:
    from station_services import fetch_weather
    return plain(fetch_weather(lat, lon))



def location_suggestions(query_text: str, limit: int = 80) -> list[dict]:
    """Instant lookup against curated cities and archived station coordinates.

    No public geocoder is called on keystrokes. A city suggestion is only a
    representative point, while an archive station has an actual stored
    coordinate and still isn't a verified live pollution measurement.
    """
    from math import isfinite
    q = ' '.join(str(query_text or '').casefold().split())
    if len(q) < 2:
        return []
    limit = max(1, min(int(limit), 100))
    result = []
    for area in PRIORITY_AREAS:
        city = str(area['name'])
        state = str(area['state'])
        if q in city.casefold() or q in state.casefold():
            result.append({
                'label': f'{city}, {state}, India (city reference point)',
                'latitude': float(area['lat']),
                'longitude': float(area['lon']),
                'type': 'city_reference',
                'source': 'Project-curated city reference point',
                'city': city,
            })
    try:
        with database() as con:
            # Only station metadata (no raw readings) and parameterized query.
            # Matching a city name such as "hyd" lists stations in that city.
            pattern = '%' + q.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
            rows = query(con, """
                SELECT id, name, city, state, latitude, longitude
                FROM stations
                WHERE LOWER(name) LIKE %s ESCAPE '\\\\'
                   OR LOWER(city) LIKE %s ESCAPE '\\\\'
                ORDER BY CASE WHEN LOWER(name) LIKE %s ESCAPE '\\\\'
                              THEN 0 ELSE 1 END, city, name LIMIT 150
                """, (pattern, pattern, pattern))
        for s in rows:
            try:
                lat, lon = float(s['latitude']), float(s['longitude'])
            except (TypeError, ValueError, KeyError):
                continue
            if not (isfinite(lat) and isfinite(lon) and
                    -90 <= lat <= 90 and -180 <= lon <= 180):
                continue
            result.append({
                'label': f"{s['name']} — {s['city']}, {s['state']} (archived station)",
                'latitude': lat,
                'longitude': lon,
                'type': 'archived_station',
                'source': 'CPCB/OGD imported station coordinates',
                'station_id': int(s['id']),
                'city': str(s['city']),
            })
    except Exception:
        # City reference choices remain available when MySQL is offline.
        pass
    deduped, seen = [], set()
    for item in result:
        key = (round(item['latitude'], 6), round(item['longitude'], 6), item['type'])
        if key not in seen:
            seen.add(key)
            deduped.append(item)
    return deduped[:limit]

def geocode(query_text: str) -> list[dict]:
    from simple_location_service import geocode_india
    return plain(geocode_india(query_text))


def predict_location(lat: float, lon: float) -> dict:
    """Runs the EXISTING experimental pipeline; no feature or model change here."""
    from live_xgboost_service import experimental_prediction, nearest_training_site, InputUnavailable
    from pm25_alerts import assess_next_hour_pm25
    if not inside_india_box(lat, lon):
        raise InputUnavailable('Government forecasting is limited to locations in India.')
    coverage = nearest_training_site(lat, lon)
    if coverage['outside_evaluated_coverage']:
        raise InputUnavailable(
            f'Experimental XGBoost forecast unavailable: nearest historical training site is '
            f'{coverage["distance_km"]:.1f} km away (50 km coverage rule). '
            'Modelled current pollutant information remains available on the Government Overview page.')
    result = experimental_prediction(lat, lon)
    inference = result['inference']
    observation = result['observation']
    provenance = result.get('provenance', {})
    predicted = float(inference['predicted_pm25_ugm3'])
    modelled_input = float(observation['PM2_5_ugm3'])
    alert, alert_error = None, None
    try:
        alert = assess_next_hour_pm25(predicted, modelled_input, result['recent_modelled_pm25_ugm3'])
    except ValueError as exc:
        alert_error = str(exc)
    features = [{'name': name, 'value': value,
                 'origin': provenance.get(name, 'Computed from timestamp or modelled PM2.5 history')}
                for name, value in result['features'].items()]
    return plain({
        'model': inference.get('model', 'XGBoost'),
        'execution': inference.get('execution'),
        'predicted_pm25_ugm3': predicted,
        'input_pm25_modelled': modelled_input,
        'predicted_change': predicted - modelled_input,
        'input_time_ist': result['anchor_time_ist'],
        'target_time_ist': result['target_time_ist'],
        'site_coverage': result['site_coverage'],
        'feature_count': len(features),
        'features': features,
        'estimated_fields': list(result.get('estimated_fields') or []),
        'interpolated_pm25_history_hours': result.get('interpolated_pm25_history_hours', 0),
        'alert': alert,
        'alert_error': alert_error,
        'disclaimer': 'Experimental prediction from modelled and imputed inputs. Not a verified station measurement.',
    })


# ---------- project artifact status (no ML artifact is created or altered) --

def _find(patterns: list[str]) -> list[str]:
    hits = set()
    for pattern in patterns:
        for path in ROOT.rglob(pattern):
            parts = set(path.relative_to(ROOT).parts)
            if parts & {'migration', 'tests', 'tests_xgboost', 'tests_live', 'tests_simple',
                        'tests_alert', 'tests_mysql', 'tests_web', '__pycache__', 'web'}:
                continue
            if path.is_file():
                hits.add(str(path.relative_to(ROOT)))
    return sorted(hits)


def system_status() -> dict:
    artifacts = [
        {'id': 'xgboost_model', 'name': 'Bundled trained XGBoost (default local inference)',
         'found': _find(['xgboost_advanced.joblib'])},
        {'id': 'historical_reference', 'name': 'Historical input reference (historical_input_reference.csv.gz)',
         'found': _find(['historical_input_reference.csv.gz'])},
        {'id': 'test_predictions', 'name': 'Saved historical test predictions (test_predictions_with_baselines.csv)',
         'found': _find(['test_predictions_with_baselines.csv'])},
        # {'id': 'anomaly_review', 'name': 'Anomaly review episodes and flagged observations',
        #  'found': [p for p in ('anomaly_review/anomaly_episode_review.csv',
        #                        'anomaly_review/flagged_observations_recalibrated.csv') if (ROOT / p).exists()]}
        {'id': 'anomaly_review', 'name': 'Anomaly review episodes and flagged observations',
 'found': [p for p in ('ml_artifacts/anomaly_episodes_final.csv',
                       'ml_artifacts/flagged_observations_final.csv')
           if (ROOT / p).exists()]},
        {'id': 'shap', 'name': 'SHAP explanation outputs', 'found': _find(['*shap*', '*SHAP*'])},
        {'id': 'kmeans', 'name': 'K-Means clustering outputs', 'found': _find(['*kmeans*', '*KMeans*', '*k_means*'])},
    ]
    for item in artifacts:
        item['available'] = bool(item['found'])
    return {'artifacts': artifacts,
            'missing': [a['name'] for a in artifacts if not a['available']],
            'note': 'Missing artifacts are reported, never regenerated or substituted.'}
