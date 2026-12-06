"""Service layer for the HTML/CSS/JS front end.

Pure orchestration: every function receives a `providers` object, so tests can
replace all network access. `Providers` is the real implementation (Open-Meteo
air quality and weather, the saved XGBoost model through live_xgboost_service).

All pollutant values are Open-Meteo/CAMS *modelled* concentrations. They are
never presented as government sensor readings.
"""
from __future__ import annotations

import math
import threading
import time
from pathlib import Path

import pandas as pd

from stakeholder_logic import (
    PRIORITY_AREAS, POLLUTANT_ORDER, UNITS, SCREENING_THRESHOLDS, inside_india_box,
    pm25_verdict, possible_indicators, rank_by_pm25,
)

ROOT = Path(__file__).resolve().parent
SOURCE_LABEL = 'Open-Meteo / CAMS modelled air quality'

# Provider hourly names -> display names (same mapping as simple_location_service).
KEY_TO_NAME = {'pm2_5': 'PM2.5', 'pm10': 'PM10', 'carbon_monoxide': 'CO',
               'nitrogen_dioxide': 'NO₂', 'sulphur_dioxide': 'SO₂', 'ozone': 'O₃', 'dust': 'Dust'}
NAME_TO_KEY = {v: k for k, v in KEY_TO_NAME.items()}

# Results reported in the project's own evaluation (118,288 matching test rows).
MODEL_COMPARISON = (
    {'model': 'Random Forest', 'mae': 1.7823, 'rmse': 3.9204, 'r2': 0.97853},
    {'model': 'XGBoost', 'mae': 1.8876, 'rmse': 3.8923, 'r2': 0.97884},
    {'model': 'Persistence (repeat last hour)', 'mae': 2.3444, 'rmse': 4.4914, 'r2': 0.97182},
    {'model': 'Seasonal naive (same hour yesterday)', 'mae': 8.5575, 'rmse': 13.7658, 'r2': 0.73532},
)


class DataUnavailable(RuntimeError):
    """A needed provider or file is unavailable (maps to HTTP 503)."""


class InvalidRequest(ValueError):
    """The request cannot be answered as asked (maps to HTTP 422)."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def jsonable(value):
    """Recursively convert pandas/numpy values to JSON-safe Python values."""
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, pd.DataFrame):
        return jsonable(value.to_dict('records'))
    if isinstance(value, pd.Timestamp):
        return None if pd.isna(value) else value.isoformat()
    if hasattr(value, 'isoformat') and not isinstance(value, str):
        return value.isoformat()
    if hasattr(value, 'item') and not isinstance(value, (str, bytes)):
        try:
            return jsonable(value.item())
        except (ValueError, AttributeError):
            pass
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    return value


def validate_coords(lat, lon):
    try:
        la, lo = float(lat), float(lon)
    except (TypeError, ValueError):
        raise InvalidRequest('Latitude and longitude must be numbers.') from None
    if not (math.isfinite(la) and math.isfinite(lo) and -90 <= la <= 90 and -180 <= lo <= 180):
        raise InvalidRequest('Coordinates are outside the valid range.')
    return la, lo


def require_india(lat, lon):
    if not inside_india_box(lat, lon):
        raise InvalidRequest('This tool covers India only. Pick a point inside India.')


class TTLCache:
    """Tiny thread-safe time-based cache for provider responses."""

    def __init__(self, ttl=900, max_items=256):
        self.ttl, self.max_items = ttl, max_items
        self._data, self._lock = {}, threading.Lock()

    def get_or_set(self, key, factory):
        now = time.monotonic()
        with self._lock:
            hit = self._data.get(key)
            if hit and now - hit[0] < self.ttl:
                return hit[1]
        value = factory()          # outside the lock: network calls can be slow
        with self._lock:
            if len(self._data) >= self.max_items:
                self._data.pop(next(iter(self._data)))
            self._data[key] = (now, value)
        return value


# ---------------------------------------------------------------------------
# Real providers
# ---------------------------------------------------------------------------
class Providers:
    """Network-backed data access. Replace in tests with a fake of the same shape."""

    def __init__(self, session=None, ttl=900):
        self.session = session
        self.cache = TTLCache(ttl=ttl)

    @staticmethod
    def _k(*parts):
        return tuple(round(p, 3) if isinstance(p, float) else p for p in parts)

    def air_now(self, lat, lon):
        from simple_location_service import get_air_quality
        return self.cache.get_or_set(self._k('air', lat, lon),
                                     lambda: get_air_quality(lat, lon, session=self.session))

    def weather_now(self, lat, lon):
        from live_xgboost_service import WEATHER_URL
        from simple_location_service import _get

        def fetch():
            data = _get(WEATHER_URL, {
                'latitude': lat, 'longitude': lon,
                'current': 'temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,precipitation,pressure_msl,shortwave_radiation',
                'timezone': 'Asia/Kolkata', 'wind_speed_unit': 'kmh',
                'precipitation_unit': 'mm', 'temperature_unit': 'celsius',
            }, session=self.session)
            cur = data.get('current') or {}
            return {'temperature_c': cur.get('temperature_2m'), 'humidity_percent': cur.get('relative_humidity_2m'),
                    'wind_speed_kmh': cur.get('wind_speed_10m'), 'wind_direction_deg': cur.get('wind_direction_10m'),
                    'precipitation_mm': cur.get('precipitation'), 'pressure_hpa': cur.get('pressure_msl'),
                    'shortwave_radiation_wm2': cur.get('shortwave_radiation'),
                    'time': cur.get('time')}
        return self.cache.get_or_set(self._k('wx', lat, lon), fetch)

    def many_current(self, areas):
        """Current modelled values for several places in ONE provider request."""
        import requests
        from simple_location_service import AIR_URL, POLLUTANTS, _value_micrograms

        def fetch():
            params = {'latitude': ','.join(str(a['lat']) for a in areas),
                      'longitude': ','.join(str(a['lon']) for a in areas),
                      'current': ','.join(POLLUTANTS), 'timezone': 'Asia/Kolkata'}
            try:
                resp = (self.session or requests).get(AIR_URL, params=params, timeout=(5, 20))
                resp.raise_for_status()
                payload = resp.json()
            except Exception:
                raise DataUnavailable('The air-quality provider is unavailable. Try again shortly.') from None
            if isinstance(payload, dict):
                payload = [payload]
            if not isinstance(payload, list) or len(payload) != len(areas):
                raise DataUnavailable('The air-quality provider returned an unexpected response.')
            out = []
            for area, item in zip(areas, payload):
                cur, units = item.get('current') or {}, item.get('current_units') or {}
                values = {name: _value_micrograms(cur.get(key), units.get(key), co=(key == 'carbon_monoxide'))
                          for key, name in POLLUTANTS.items()}
                out.append({'id': area['id'], 'values': values, 'time': cur.get('time')})
            return out
        return self.cache.get_or_set(self._k('many', tuple(a['id'] for a in areas)), fetch)

    def air_extended(self, lat, lon):
        """Raw provider payload with recent hours and the next hours (for researchers)."""
        from simple_location_service import AIR_URL, POLLUTANTS, _get
        return self.cache.get_or_set(self._k('ext', lat, lon), lambda: _get(AIR_URL, {
            'latitude': lat, 'longitude': lon, 'hourly': ','.join(POLLUTANTS),
            'current': ','.join(POLLUTANTS), 'past_days': 4, 'forecast_days': 2,
            'timezone': 'Asia/Kolkata'}, session=self.session))

    def xgb_forecast(self, lat, lon):
        from live_xgboost_service import experimental_prediction
        return self.cache.get_or_set(self._k('xgb', lat, lon),
                                     lambda: experimental_prediction(lat, lon, session=self.session))


# ---------------------------------------------------------------------------
# Government
# ---------------------------------------------------------------------------
def priority_areas():
    return [dict(a) for a in PRIORITY_AREAS]


def government_overview(providers):
    """Latest modelled values for every priority area, highest PM2.5 first."""
    areas = list(PRIORITY_AREAS)
    current = {c['id']: c for c in providers.many_current(areas)}
    rows = []
    for a in areas:
        c = current.get(a['id']) or {}
        vals = c.get('values') or {}
        pm25 = vals.get('PM2.5')
        rows.append({'id': a['id'], 'name': a['name'], 'state': a['state'], 'lat': a['lat'], 'lon': a['lon'],
                     'pm25': None if pm25 is None else round(pm25, 1),
                     'pm10': None if vals.get('PM10') is None else round(vals['PM10'], 1),
                     'band': None, 'as_of': c.get('time')})
    return {'source': SOURCE_LABEL,
            'selection_note': 'Priority areas are a fixed list of large metropolitan areas chosen by the project team. '
                              'They are not computed from population-density data.',
            'areas': jsonable(rank_by_pm25(rows))}


def government_report(providers, lat, lon, name=None):
    la, lo = validate_coords(lat, lon)
    require_india(la, lo)
    air = providers.air_now(la, lo)
    values = {k: air['values'].get(k) for k in POLLUTANT_ORDER}
    weather, weather_note = None, None
    try:
        weather = providers.weather_now(la, lo)
    except (RuntimeError, ValueError):
        weather_note = 'Weather was unavailable, so wind-based hints were skipped.'
    pm25, pm10 = values.get('PM2.5'), values.get('PM10')
    ratio = round(pm10 / pm25, 2) if pm25 and pm10 and pm25 > 0 else None

    hist = air.get('hourly_history')
    history = {'times': [], 'series': {n: [] for n in POLLUTANT_ORDER}}
    if isinstance(hist, pd.DataFrame) and not hist.empty:
        history['times'] = [t.isoformat() for t in pd.to_datetime(hist['time'])]
        for key, display in KEY_TO_NAME.items():
            if key in hist:
                history['series'][display] = [None if pd.isna(v) else float(v) for v in hist[key]]

    pollutants = []
    for n in POLLUTANT_ORDER:
        v = values.get(n)
        pollutants.append({'name': n, 'value': None if v is None else round(v, 1),
                           'unit': UNITS[n], 'band': None, 'source_note': 'Current-hour modelled estimate'})
    notes = ['All shown pollutant values are single-hour Open-Meteo/CAMS estimates, not government station readings.',
             'No CPCB category is assigned to single-hour pollutant values. Source hints are project screening rules, not confirmed causes.']
    if weather_note:
        notes.append(weather_note)
    return jsonable({
        'source': SOURCE_LABEL,
        'location': {'name': name or f'{la:.3f}, {lo:.3f}', 'lat': la, 'lon': lo,
                     'grid_lat': air.get('grid_latitude'), 'grid_lon': air.get('grid_longitude')},
        'as_of': air.get('current_time'),
        'pollutants': pollutants,
        'pm10_to_pm25_ratio': ratio,
        'weather': weather,
        'indicators': possible_indicators(values, weather),
        'history': history,
        'notes': notes,
    })


def list_archived_stations(query='', state='', limit=200):
    """Search the MySQL archive of government stations. Fails softly when MySQL is off."""
    try:
        from mysql_store import connect
        from overview_service import filter_directory, map_points, station_directory
        con = connect()
        try:
            df = station_directory(con)
        finally:
            con.close()
    except Exception as exc:
        return {'available': False, 'stations': [], 'states': [],
                'message': 'The MySQL station archive is not reachable. ' + str(exc)[:160]}
    df = map_points(df)
    states = sorted(df['state'].dropna().unique().tolist()) if not df.empty else []
    df = filter_directory(df, state=state or 'All states', search=query or '', only_mappable=True)
    limit = max(1, min(int(limit), 500))
    rows = [{'id': int(r.id), 'name': r.station, 'city': r.city, 'state': r.state,
             'lat': float(r.latitude), 'lon': float(r.longitude),
             'readings': int(r.archived_readings)} for r in df.head(limit).itertuples()]
    return {'available': True, 'total_matches': int(len(df)), 'states': states, 'stations': rows,
            'note': 'Archived government snapshot. Coordinates are stored; values here are not used by the forecast.'}


# ---------------------------------------------------------------------------
# Citizen: CPCB *PM2.5* category based on 24 complete modelled hourly values.
# ---------------------------------------------------------------------------
def pm25_24h_summary(air: dict) -> dict:
    """Consecutive, timestamp-validated 24h *modelled* mean ending at current hour.

    Refuse any category when fewer than 24 complete hours exist, even if an
    external next-hour forecast is available. Never fill missing hours or use
    provider future hours in this category calculation.
    """
    raw_anchor = air.get('current_time')
    hist = air.get('hourly_history')
    try:
        anchor = pd.Timestamp(raw_anchor).floor('h')
        if pd.isna(anchor) or anchor.tzinfo is not None:
            raise ValueError('Invalid modelled provider time')
    except (TypeError, ValueError):
        raise DataUnavailable('Provider did not return a valid local current hour.') from None

    info = {'available': False, 'average': None, 'valid_hours': 0,
            'required_hours': 24, 'start_time': (anchor - pd.Timedelta(hours=23)).isoformat(),
            'end_time': anchor.isoformat()}
    if not isinstance(hist, pd.DataFrame) or hist.empty or not {'time','pm2_5'}.issubset(hist.columns):
        return info
    frame = hist[['time','pm2_5']].copy()
    frame['time'] = pd.to_datetime(frame['time'], errors='coerce')
    frame['pm2_5'] = pd.to_numeric(frame['pm2_5'], errors='coerce')
    frame = frame.dropna(subset=['time','pm2_5'])
    frame = frame[(frame['pm2_5'] >= 0) & frame['pm2_5'].map(math.isfinite)]
    expected = pd.date_range(end=anchor, periods=24, freq='h')
    frame = frame[frame.time.isin(expected)]
    if frame.time.duplicated().any():
        raise DataUnavailable('Duplicate provider hours; no 24-hour category can be computed.')
    info['valid_hours'] = int(len(frame))
    if len(frame) != 24:
        return info
    ordered = frame.set_index('time')['pm2_5'].reindex(expected)
    if ordered.isna().any():
        return info
    info['available'] = True
    info['average'] = round(float(ordered.mean()), 2)
    return info


def citizen_verdict(providers, lat, lon):
    """24-hour modelled PM2.5 classification, plus separate eligible XGBoost."""
    from live_xgboost_service import InputUnavailable, nearest_training_site
    la, lo = validate_coords(lat, lon)
    require_india(la, lo)
    air = providers.air_now(la, lo)
    summary = pm25_24h_summary(air)
    coverage = nearest_training_site(la, lo)
    forecast = {'available': False, 'predicted_pm25': None, 'target_time': None,
                'reason': None, 'within_training_coverage': not coverage['outside_evaluated_coverage'],
                'nearest_training_site_km': coverage['distance_km']}
    if coverage['outside_evaluated_coverage']:
        forecast['reason'] = (f"Forecast unavailable: nearest trained location is "
                              f"{coverage['distance_km']:.0f} km away (limit 50 km).")
    else:
        try:
            run = providers.xgb_forecast(la, lo)
            predicted = float(run['inference']['predicted_pm25_ugm3'])
            if not math.isfinite(predicted) or predicted < 0:
                raise ValueError('Invalid model forecast')
            forecast.update({'available': True, 'predicted_pm25': round(predicted, 1),
                             'target_time': run.get('target_time_ist')})
        except (InputUnavailable, ValueError, RuntimeError) as exc:
            forecast['reason'] = 'XGBoost forecast unavailable: ' + str(exc)[:140]

    if summary['available']:
        result = pm25_verdict(summary['average'])
    else:
        result = {'verdict': 'unavailable', 'headline': 'Insufficient 24-hour data',
                  'band': None, 'pm25': None, 'threshold': 60.0}

    result.update({'basis': '24-hour modelled PM2.5 mean',
                   'for_time': summary['end_time'],
                   'averaging': summary,
                   'current_pm25': air.get('values',{}).get('PM2.5'),
                   'forecast': forecast,
                   'location': {'lat': la, 'lon': lo}, 'source': SOURCE_LABEL,
                   'limitations': ('Category is based on 24 consecutive modelled hourly PM2.5 values '
                                   'and CPCB PM2.5 concentration breakpoints. It is NOT official multi-pollutant AQI, '
                                   'measured station data, or proof that the air is safe. '
                                   'The one-hour XGBoost forecast is shown separately and has unverified live accuracy.')})
    return jsonable(result)


# ---------------------------------------------------------------------------
# Researcher
# ---------------------------------------------------------------------------
def research_forecast(providers, lat, lon, pollutant):
    from live_xgboost_service import InputUnavailable, _hourly_frame, nearest_training_site
    from simple_location_service import _value_micrograms
    la, lo = validate_coords(lat, lon)
    require_india(la, lo)
    if pollutant not in NAME_TO_KEY:
        raise InvalidRequest('Choose one of: ' + ', '.join(POLLUTANT_ORDER))
    key = NAME_TO_KEY[pollutant]
    air = providers.air_extended(la, lo)
    frame, units = _hourly_frame(air, list(KEY_TO_NAME))
    anchor_raw = (air.get('current') or {}).get('time')
    if not anchor_raw:
        raise DataUnavailable('The provider did not report a current time.')
    anchor = pd.Timestamp(anchor_raw).floor('h')
    conv = lambda raw: _value_micrograms(raw, units.get(key), co=(key == 'carbon_monoxide'))
    series = [(t, conv(v)) for t, v in frame[key].items()]
    past = [(t, v) for t, v in series if t <= anchor][-72:]
    current = next((v for t, v in reversed(past) if v is not None), None)
    provider_next = next((v for t, v in series if t == anchor + pd.Timedelta(hours=1)), None)

    out = {
        'pollutant': pollutant, 'unit': UNITS[pollutant], 'source': SOURCE_LABEL,
        'location': {'lat': la, 'lon': lo}, 'as_of': anchor.isoformat(),
        'target_time': (anchor + pd.Timedelta(hours=1)).isoformat(),
        'current': None if current is None else round(current, 2),
        'persistence': None if current is None else round(current, 2),
        'provider_forecast': None if provider_next is None else round(provider_next, 2),
        'history': {'times': [t.isoformat() for t, _ in past], 'values': [v for _, v in past]},
        'our_model': {'available': False, 'value': None, 'reason': None},
        'coverage': nearest_training_site(la, lo),
        'band': None,  # no CPCB category from a single-hour value
        'notes': [],
    }
    if pollutant != 'PM2.5':
        out['our_model']['reason'] = ('Our trained model predicts PM2.5 only. For this pollutant the chart shows the '
                                      'provider forecast and the repeat-last-hour baseline.')
    elif out['coverage']['outside_evaluated_coverage']:
        out['our_model']['reason'] = (f"Outside the 50 km coverage rule: the nearest tested area is "
                                      f"{out['coverage']['distance_km']:.0f} km away.")
    else:
        try:
            result = providers.xgb_forecast(la, lo)
            out['our_model'].update({
                'available': True, 'value': round(float(result['inference']['predicted_pm25_ugm3']), 2),
                'execution': result['inference'].get('execution'),
                'estimated_inputs': result.get('estimated_fields', []),
                'interpolated_history_hours': result.get('interpolated_pm25_history_hours', 0),
                'input_status': result.get('input_status'),
            })
        except (InputUnavailable, ValueError, RuntimeError) as exc:
            out['our_model']['reason'] = 'The model could not run: ' + str(exc)[:200]
    out['notes'] = [
        'Inputs are modelled values, so the historical test accuracy (R² 0.979) does not automatically apply here.',
        'Compare any forecast with the repeat-last-hour baseline before trusting it.',
        'No official CPCB pollutant category is assigned to a single-hour modelled value.',
    ]
    return jsonable(out)


def research_evidence(root=ROOT):
    """Documented model results, imputation validation and anomaly summary."""
    root = Path(root)
    result = {'model_comparison': list(MODEL_COMPARISON),
              'model_comparison_note': 'Reported in the project evaluation on 118,288 matching test rows (June to November 2025).'}
    imp = root / 'imputation_validation.csv'
    if imp.exists():
        df = pd.read_csv(imp)
        result['imputation'] = jsonable(df.round(3))
        result['imputation_note'] = ('Random 120-row hold-out from the historical reference. It measures how well missing '
                                     'historical values are recovered, not accuracy on live modelled inputs.')
    epi = root / 'anomaly_review' / 'anomaly_episode_review.csv'
    if epi.exists():
        df = pd.read_csv(epi)
        counts = df['episode_assessment'].value_counts().to_dict()
        top = df.sort_values('max_absolute_error_ugm3', ascending=False).head(15)
        result['anomalies'] = {
            'episodes': int(len(df)), 'flagged_hours': int(df['flagged_hours'].sum()),
            'by_assessment': counts,
            'largest': jsonable(top[['site', 'start', 'direction', 'flagged_hours', 'mean_actual_pm25_ugm3',
                                      'mean_predicted_pm25_ugm3', 'max_absolute_error_ugm3', 'episode_assessment']]),
            'note': 'Flags are unusually large forecast errors. They are candidates for review, not confirmed events.'}
    return jsonable(result)
