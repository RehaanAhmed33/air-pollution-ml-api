"""Deterministic fake providers shared by the automated tests and the browser demo."""
import math

import pandas as pd

from simple_location_service import POLLUTANTS

ANCHOR = pd.Timestamp('2026-12-02 10:00')


def profile(lat, lon):
    """Pollution level depends on place so different points give different results."""
    if lat > 27:                      # north: heavy
        base = 190.0
    elif lat > 20:
        base = 70.0
    else:                              # south: light
        base = 22.0
    values = {'PM2.5': base, 'PM10': base * (2.4 if lat > 27 and lon < 77.1 else 1.4),
              'NO₂': 20 + base * 0.45, 'SO₂': 12 + base * 0.12, 'O₃': 55 + base * 0.1,
              'CO': 300 + base * 8, 'Dust': 8 + base * 0.1}
    return values


class FakeProviders:
    def __init__(self, xgb_fails=False):
        self.xgb_fails = xgb_fails
        self.calls = []

    def air_now(self, lat, lon):
        self.calls.append(('air_now', round(lat, 2), round(lon, 2)))
        vals = profile(lat, lon)
        times = pd.date_range(end=ANCHOR, periods=72, freq='h')
        hist = {'time': times}
        for key, name in POLLUTANTS.items():
            hist[key] = [vals[name] * (1 + 0.15 * math.sin(i / 6)) for i in range(72)]
        return {'values': vals, 'hourly_history': pd.DataFrame(hist), 'current_time': ANCHOR.isoformat(),
                'grid_latitude': lat, 'grid_longitude': lon}

    def weather_now(self, lat, lon):
        return {'temperature_c': 24.0, 'humidity_percent': 55, 'wind_speed_kmh': 3.2 if lat > 27 else 14.0,
                'wind_direction_deg': 270, 'precipitation_mm': 0.0, 'pressure_hpa': 1012, 'time': ANCHOR.isoformat()}

    def many_current(self, areas):
        return [{'id': a['id'], 'values': profile(a['lat'], a['lon']), 'time': ANCHOR.isoformat()} for a in areas]

    def air_extended(self, lat, lon):
        vals = profile(lat, lon)
        times = pd.date_range(end=ANCHOR + pd.Timedelta(hours=24), periods=96 + 24, freq='h')
        hourly = {'time': [t.strftime('%Y-%m-%dT%H:%M') for t in times]}
        units = {}
        for key, name in POLLUTANTS.items():
            hourly[key] = [vals[name] * (1 + 0.1 * math.sin(i / 7)) for i in range(len(times))]
            units[key] = 'μg/m³'
        current = {'time': ANCHOR.strftime('%Y-%m-%dT%H:%M')}
        return {'hourly': hourly, 'hourly_units': units, 'current': current}

    def xgb_forecast(self, lat, lon):
        if self.xgb_fails:
            raise RuntimeError('XGBoost API timed out; Render may be starting.')
        vals = profile(lat, lon)
        return {'inference': {'predicted_pm25_ugm3': vals['PM2.5'] * 0.95, 'model': 'XGBoost',
                              'execution': 'fake'},
                'target_time_ist': (ANCHOR + pd.Timedelta(hours=1)).isoformat(),
                'estimated_fields': ['Dust_ugm3'], 'interpolated_pm25_history_hours': 0,
                'input_status': 'EXPERIMENTAL: test fixture'}


def fake_stations(q='', state='', limit=200):
    rows = [{'id': 1, 'name': 'Anand Vihar', 'city': 'Delhi', 'state': 'Delhi', 'lat': 28.65, 'lon': 77.31, 'readings': 7},
            {'id': 2, 'name': 'Banjara Hills', 'city': 'Hyderabad', 'state': 'Telangana', 'lat': 17.41, 'lon': 78.44, 'readings': 6}]
    if q:
        rows = [r for r in rows if q.lower() in (r['name'] + r['city']).lower()]
    return {'available': True, 'total_matches': len(rows), 'states': ['Delhi', 'Telangana'], 'stations': rows}
