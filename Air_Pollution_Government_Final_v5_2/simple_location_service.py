"""Live *modelled* air quality for an easy one-location dashboard.

This module intentionally never calls the saved XGBoost model. Its next-hour
value is an external Open-Meteo/CAMS forecast, not the user's trained ML output.
"""
from __future__ import annotations

from datetime import timedelta
from math import asin, cos, isfinite, radians, sin, sqrt
import pandas as pd
import requests

GEOCODE_URL = 'https://geocoding-api.open-meteo.com/v1/search'
AIR_URL = 'https://air-quality-api.open-meteo.com/v1/air-quality'
POLLUTANTS = {
    'pm2_5': 'PM2.5',
    'pm10': 'PM10',
    'carbon_monoxide': 'CO',
    'nitrogen_dioxide': 'NO₂',
    'sulphur_dioxide': 'SO₂',
    'ozone': 'O₃',
    'dust': 'Dust',
}


def _get(url, params, session=None):
    request = session or requests
    try:
        response = request.get(url, params=params, timeout=(5, 15))
        response.raise_for_status()
        data = response.json()
    except requests.Timeout:
        raise RuntimeError('The environmental data service timed out. Try again later.') from None
    except (requests.RequestException, ValueError):
        raise RuntimeError('The environmental data service is unavailable or returned invalid data.') from None
    if not isinstance(data, dict) or data.get('error'):
        raise ValueError('The data provider returned an error or unsupported location.')
    return data


def geocode_india(query: str, session=None) -> list[dict]:
    """Return user-selectable India results, never silently pick an ambiguous place."""
    if not query or len(query.strip()) < 2:
        raise ValueError('Enter at least two letters of your city or locality.')
    data = _get(GEOCODE_URL, {
        'name': query.strip(), 'count': 10, 'language': 'en',
        'format': 'json', 'countryCode': 'IN'
    }, session=session)
    found = []
    for p in data.get('results') or []:
        try:
            la, lo = float(p['latitude']), float(p['longitude'])
        except (KeyError, TypeError, ValueError):
            continue
        if p.get('country_code') != 'IN' or not (-90 <= la <= 90 and -180 <= lo <= 180):
            continue
        name = ', '.join(str(z) for z in [p.get('name'), p.get('admin1'), p.get('country')] if z)
        found.append({'label': name, 'latitude': la, 'longitude': lo})
    return found


def _value_micrograms(raw, unit, *, co=False):
    """Accept only explicit concentration units. CO can convert mg/m3 to ug/m3."""
    try:
        val = float(raw)
        if not isfinite(val) or val < 0:
            return None
    except (TypeError, ValueError):
        return None
    normalized = str(unit or '').lower().replace('μ', 'u').replace('µ', 'u')
    normalized = normalized.replace('³', '3').replace('^3', '3').replace(' ', '')
    if normalized == 'ug/m3':
        return val
    if co and normalized == 'mg/m3':
        return val * 1000
    return None


def parse_air_quality(payload: dict) -> dict:
    """Validate external API response and return current/next hour + past trend.

    Only values at/before the provider current time count as the displayed past.
    Any next-hour number is labelled as the provider's forecast, not XGBoost.
    """
    if not isinstance(payload, dict):
        raise ValueError('Invalid air-quality response')
    current = payload.get('current') or {}
    current_units = payload.get('current_units') or {}
    hourly = payload.get('hourly') or {}
    hourly_units = payload.get('hourly_units') or {}
    raw_time = current.get('time')
    if not raw_time:
        raise ValueError('Provider did not report a current observation time')
    try:
        anchor = pd.Timestamp(raw_time).floor('h')
    except (ValueError, TypeError):
        raise ValueError('Invalid provider current time') from None
    if pd.isna(anchor):
        raise ValueError('Invalid provider current time')
    times = pd.to_datetime(hourly.get('time', []), errors='coerce')
    if len(times) == 0 or pd.isna(times).all():
        raise ValueError('Hourly air-quality series is missing')
    frame = pd.DataFrame({'time': times})
    for key in POLLUTANTS:
        raw = hourly.get(key)
        if not isinstance(raw, list) or len(raw) != len(frame):
            frame[key] = [None] * len(frame)
            continue
        frame[key] = [_value_micrograms(v, hourly_units.get(key), co=(key == 'carbon_monoxide')) for v in raw]
    frame = frame.dropna(subset=['time']).sort_values('time').drop_duplicates('time', keep='last')
    available = frame.loc[frame['time'] <= anchor]
    if available.empty:
        raise ValueError('No historical hourly values at the provider current time')
    current_vals = {}
    for key, name in POLLUTANTS.items():
        val = _value_micrograms(current.get(key), current_units.get(key), co=(key == 'carbon_monoxide'))
        if val is None:
            last = available.loc[available[key].notna()]
            if not last.empty:
                val = float(last.iloc[-1][key])
        current_vals[name] = val
    # Genuine historical modelled series (NOT archived station measurements):
    # only provider timestamps at/before the current anchor, never future predictions.
    # Limit each pollutant to 72 hours for fast Government dashboard charts.
    hourly_modelled = {
        name: [
            {
                'time': row.time.isoformat(),
                'value': (None if pd.isna(getattr(row, key)) else float(getattr(row, key)))
            }
            for row in available[['time', key]].tail(72).itertuples(index=False)
        ]
        for key, name in POLLUTANTS.items()
    }
    recent = available[['time', 'pm2_5']].dropna().tail(49).copy()
    # Explicitly avoid treating irregular intervals as an hourly rise/fall.
    recent['change'] = recent['pm2_5'].diff()
    recent.loc[recent['time'].diff() != pd.Timedelta(hours=1), 'change'] = float('nan')
    next_hour = anchor + timedelta(hours=1)
    future = frame.loc[frame['time'] == next_hour, 'pm2_5'].dropna()
    next_value = float(future.iloc[-1]) if not future.empty else None
    return {
        'source': 'Open-Meteo / CAMS modelled air quality',
        'current_time': str(raw_time),
        'next_hour': next_hour.isoformat(),
        'values': current_vals,
        'next_pm25': next_value,
        'past': recent,
        'hourly_modelled': hourly_modelled,
        'grid_latitude': payload.get('latitude'),
        'grid_longitude': payload.get('longitude'),
    }


def get_air_quality(latitude, longitude, session=None):
    latitude, longitude = float(latitude), float(longitude)
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError('Invalid coordinates')
    params = {
        'latitude': latitude,
        'longitude': longitude,
        'current': ','.join(POLLUTANTS),
        'hourly': ','.join(POLLUTANTS),
        'past_days': 3,
        'forecast_days': 2,
        'timezone': 'Asia/Kolkata',
    }
    return parse_air_quality(_get(AIR_URL, params, session=session))


def unusual_hourly_changes(past: pd.DataFrame) -> tuple[pd.DataFrame, float | None]:
    """A *visual heuristic*, never a sensor anomaly diagnosis.

    Threshold: maximum of 5 ug/m3 and three times the median absolute change.
    """
    data = past.dropna(subset=['change']).copy()
    if data.empty:
        return data, None
    deltas = data['change'].abs()
    threshold = max(5.0, 3.0 * float(deltas.median())) if len(data) >= 8 else None
    data['direction'] = data['change'].map(lambda x: 'Increase' if x > 0 else 'Decrease' if x < 0 else 'No change')
    data['unusual'] = (data['change'].abs() >= threshold) if threshold is not None else False
    return data, threshold


def distance_km(lat1, lon1, lat2, lon2):
    a = sin(radians(float(lat2) - float(lat1)) / 2)**2 + cos(radians(float(lat1))) * cos(radians(float(lat2))) * sin(radians(float(lon2) - float(lon1)) / 2)**2
    return 6371.0088 * 2 * asin(min(1.0, sqrt(a)))


def nearest_archived_station(latitude, longitude, max_distance=30):
    """Query MySQL for the closest archived government station.

    Data is a historical imported snapshot (unknown measurement units), not a
    validated real-time concentration. No fallback to SQLite.
    """
    from mysql_store import connect, fetch_df
    try:
        con=connect()
        try:
            stations=fetch_df(con, """SELECT id,name,city,state,latitude,longitude
                FROM stations WHERE latitude IS NOT NULL AND longitude IS NOT NULL""")
            if stations.empty:
                return None
            stations['km']=[distance_km(latitude,longitude,x,y) for x,y in
                zip(stations.latitude,stations.longitude)]
            nearest=stations.sort_values('km').iloc[0]
            if float(nearest.km)>max_distance:
                return None
            readings=fetch_df(con,"""SELECT r.pollutant,r.raw_avg,r.source_time,sn.imported_at
                FROM readings r JOIN snapshots sn ON sn.id=r.snapshot_id
                WHERE r.station_id=%s ORDER BY r.source_time DESC,sn.imported_at DESC""",
                (int(nearest.id),))
            if not readings.empty:
                readings=readings.drop_duplicates('pollutant').sort_values('pollutant')
            return {'station':str(nearest['name']),'city':str(nearest['city']),
                    'state':str(nearest['state']),'distance_km':round(float(nearest.km),1),
                    'readings':readings}
        finally:
            con.close()
    except RuntimeError:
        raise
    except Exception as exc:
        raise ValueError('MySQL archived monitoring database unavailable; check README_MYSQL.md.') from exc
