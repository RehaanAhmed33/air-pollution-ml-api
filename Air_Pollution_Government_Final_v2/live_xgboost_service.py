"""Experimental one-hour XGBoost inference with *modelled* hourly environmental inputs.

Does NOT claim measured CPCB readings or accuracy validated on live data.
Missing individual inputs use a historical nearest-analogue estimator trained on
past original-data rows. Missing PM2.5 history is never replaced en masse.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from math import asin, cos, isfinite, radians, sin, sqrt
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from feature_builder import FEATURES, RAW, build_features
from simple_location_service import AIR_URL, POLLUTANTS, _get, _value_micrograms

ROOT = Path(__file__).resolve().parent
WEATHER_URL = 'https://api.open-meteo.com/v1/forecast'
REMOTE_API_DEFAULT = 'https://air-pollution-ml-api.onrender.com'
WEATHER_KEYS = {
    'Temp_2m_C': 'temperature_2m',
    'Humidity_Percent': 'relative_humidity_2m',
    'Wind_Speed_10m_kmh': 'wind_speed_10m',
    'Wind_Dir_10m': 'wind_direction_10m',
    'Precipitation_mm': 'precipitation',
    'Pressure_MSL_hPa': 'pressure_msl',
}
WEATHER_UNITS = {
    'Temp_2m_C': {'°c', 'c'},
    'Humidity_Percent': {'%'},
    'Wind_Speed_10m_kmh': {'km/h'},
    'Wind_Dir_10m': {'°', 'degree', 'degrees'},
    'Precipitation_mm': {'mm'},
    'Pressure_MSL_hPa': {'hpa'},
}
AIR_KEYS = {
    'PM2_5_ugm3': 'pm2_5',
    'PM10_ugm3': 'pm10',
    'CO_ugm3': 'carbon_monoxide',
    'NO2_ugm3': 'nitrogen_dioxide',
    'SO2_ugm3': 'sulphur_dioxide',
    'O3_ugm3': 'ozone',
    'Dust_ugm3': 'dust',
}
REFERENCE_FILE = ROOT / 'historical_input_reference.csv.gz'
TRAINING_COORDS = ROOT / 'api' / 'training_site_coordinates.csv'


class InputUnavailable(ValueError):
    """Input is unavailable, or would require unjustified invented values."""


def _validate_coords(latitude, longitude):
    lat, lon = float(latitude), float(longitude)
    if not (isfinite(lat) and isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        raise InputUnavailable('Invalid location coordinates')
    return lat, lon


def fetch_modelled_inputs(latitude, longitude, session=None):
    """Fetch archived model output up to the present, never next-hour labels as inputs."""
    lat, lon = _validate_coords(latitude, longitude)
    air = _get(AIR_URL, {
        'latitude': lat, 'longitude': lon,
        'hourly': ','.join(POLLUTANTS),
        'current': ','.join(POLLUTANTS),
        'past_days': 9, 'forecast_days': 1,
        'timezone': 'Asia/Kolkata',
    }, session=session)
    weather = _get(WEATHER_URL, {
        'latitude': lat, 'longitude': lon,
        'hourly': ','.join(WEATHER_KEYS.values()),
        'past_days': 2, 'forecast_days': 1,
        'timezone': 'Asia/Kolkata',
        'wind_speed_unit': 'kmh',
        'precipitation_unit': 'mm',
        'temperature_unit': 'celsius',
    }, session=session)
    return air, weather


def _hourly_frame(payload, keys):
    if not isinstance(payload, dict) or not isinstance(payload.get('hourly'), dict):
        raise InputUnavailable('Provider did not return an hourly dataset')
    hourly = payload['hourly']
    raw_t = hourly.get('time') or []
    timestamps = pd.to_datetime(raw_t, errors='coerce')
    if len(timestamps) == 0 or pd.isna(timestamps).all():
        raise InputUnavailable('Provider did not return usable hourly timestamps')
    if len(timestamps) != len(set(timestamps)):
        raise InputUnavailable('Provider returned duplicate hourly timestamps')
    df = pd.DataFrame({'time': timestamps})
    for name in keys:
        arr = hourly.get(name)
        df[name] = arr if isinstance(arr, list) and len(arr) == len(df) else [None]*len(df)
    df = df.dropna(subset=['time']).sort_values('time').set_index('time')
    return df, (payload.get('hourly_units') or {})


def _safe_float(value, minimum=None, maximum=None):
    try:
        f = float(value)
        if not isfinite(f) or (minimum is not None and f < minimum) or (maximum is not None and f > maximum):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _run_length_missing(mask):
    longest = current = 0
    for x in mask:
        current = current + 1 if x else 0
        longest = max(longest, current)
    return longest


def _history_from_model(air_frame, units, anchor):
    if str(units.get('pm2_5', '')).lower().replace('μ','µ').strip() not in ('µg/m³','µg/m3','ug/m3'):
        raise InputUnavailable('Air-quality PM2.5 concentration units are missing or incompatible')
    index = pd.date_range(end=anchor, periods=169, freq='h')
    pm = pd.to_numeric(air_frame['pm2_5'].reindex(index), errors='coerce')
    pm = pm.where(pm.ge(0) & np.isfinite(pm), np.nan)
    if pd.isna(pm.iloc[-1]):
        raise InputUnavailable('Current modelled PM2.5 is missing; cannot anchor a forecast')
    bad = pm.isna()
    n = int(bad.sum())
    if n > 12 or _run_length_missing(bad.to_list()) > 3:
        raise InputUnavailable(f'Hourly PM2.5 history has {n} missing hours (longest gap {_run_length_missing(bad.to_list())}); no reliable experimental feature history')
    # Uses only timestamps <= anchor; no one-hour-ahead provider PM2.5 is touched.
    complete = pm.interpolate(method='time', limit_direction='both')
    if complete.isna().any():
        raise InputUnavailable('Unable to reconstruct the hourly PM2.5 input history')
    history = [
        {'Datetime': t.to_pydatetime(), 'PM2_5_ugm3': float(v)}
        for t, v in complete.iloc[:-1].items()
    ]
    return float(complete.iloc[-1]), history, n


def _haversine(lat1, lon1, lat2, lon2):
    phi1, phi2 = radians(float(lat1)), radians(float(lat2))
    dphi = phi2-phi1
    dl = radians(float(lon2)-float(lon1))
    a = sin(dphi/2)**2 + cos(phi1)*cos(phi2)*sin(dl/2)**2
    return 6371.0088 * 2 * asin(min(1, sqrt(a)))


def nearest_training_site(lat, lon, file=TRAINING_COORDS):
    sites = pd.read_csv(file)
    near = [( _haversine(lat, lon, row.Latitude, row.Longitude), float(row.Latitude), float(row.Longitude)) for row in sites.itertuples()]
    km, slat, slon = min(near)
    return {'distance_km': round(km, 1), 'latitude': slat, 'longitude': slon,
            'outside_evaluated_coverage': km > 50.0}


def load_reference(path=REFERENCE_FILE):
    file = Path(path)
    if not file.exists():
        raise InputUnavailable('Historical reference file missing: historical_input_reference.csv.gz')
    return pd.read_csv(file)


def estimate_missing_value(target, known, lat, lon, anchor, reference):
    """Weighted historical analogue estimate. Never interpreted as a sensor measurement.

    Condition on geography, time of year/hour, and compatible known pollution/weather.
    Returns (estimate, metadata); deterministic and training-period reference only.
    """
    if target not in reference.columns:
        raise InputUnavailable(f'No historical reference for {target}')
    eligible = reference[reference[target].notna() & reference[target].ge(0)].copy()
    if eligible.empty:
        raise InputUnavailable('Missing-pollutant historical reference has no usable observations')
    # Numerically comparable contextual dimensions; direct circular distances for month/hour.
    latdiff = (pd.to_numeric(eligible['Latitude']) - lat).to_numpy(dtype=float)
    londiff = (pd.to_numeric(eligible['Longitude']) - lon).to_numpy(dtype=float)
    distance2 = (latdiff/7)**2 + (londiff/7)**2
    score = distance2 * 3.0
    hour_d = np.abs(eligible['hour'].to_numpy(float) - anchor.hour)
    month_d = np.abs(eligible['month'].to_numpy(float) - anchor.month)
    score += (np.minimum(hour_d,24-hour_d)/9)**2
    score += (np.minimum(month_d,12-month_d)/4)**2
    for key, scale in [('PM2_5_ugm3',55), ('Temp_2m_C',12), ('Humidity_Percent',35), ('Wind_Speed_10m_kmh',12)]:
        if key == target: continue
        value = _safe_float(known.get(key))
        if value is not None and key in eligible:
            differences = (pd.to_numeric(eligible[key],errors='coerce').to_numpy(float)-value)/scale
            score += np.where(np.isfinite(differences),np.minimum(differences**2,25.0),15.0)
    selected = np.argsort(score)[:25]
    analogues = eligible.iloc[selected]
    scores = np.maximum(score[selected], 0.025)
    weights = 1/np.sqrt(scores)
    estimated = float(np.average(analogues[target].to_numpy(float), weights=weights))
    return max(0., estimated), {'method':'25-nearest historical analogues', 'donor_count':len(analogues), 'source':'Original training-period dataset (before 2025)', 'nearest_training_distance_km':nearest_training_site(lat,lon)['distance_km']}


def _weather_value(raw, units, key):
    unit = str(units.get(WEATHER_KEYS[key], '')).lower().replace(' ', '')
    if unit not in WEATHER_UNITS[key]:
        return None
    minimum, maximum = (0,100) if key=='Humidity_Percent' else ((0,None) if key=='Precipitation_mm' else (None,None))
    return _safe_float(raw, minimum, maximum)


def prepare_experimental_features(lat, lon, air, weather, reference=None):
    lat, lon = _validate_coords(lat,lon)
    current = air.get('current') or {}
    current_time = current.get('time')
    if not current_time:
        raise InputUnavailable('No provider current timestamp')
    try:
        anchor = pd.Timestamp(current_time).floor('h')
    except Exception:
        raise InputUnavailable('Invalid provider timestamp') from None
    if anchor.tzinfo is not None:
        raise InputUnavailable('Expected local timezone-naive timestamps from Asia/Kolkata')
    airframe, airunits = _hourly_frame(air, list(POLLUTANTS))
    weatherframe, weatherunits = _hourly_frame(weather, list(WEATHER_KEYS.values()))
    pm, history, missing_hours = _history_from_model(airframe, airunits, anchor)
    if anchor not in weatherframe.index:
        raise InputUnavailable('Weather provider has no matching hour for PM2.5 input')
    obs = {'Latitude':lat, 'Longitude':lon, 'Datetime':anchor.to_pydatetime(), 'PM2_5_ugm3':pm}
    provenance = {'PM2_5_ugm3': 'Open-Meteo/CAMS modelled hourly'}
    known = dict(obs)
    for field, key in WEATHER_KEYS.items():
        value = _weather_value(weatherframe.loc[anchor,key], weatherunits, field)
        if value is None:
            obs[field]=None
        else:
            obs[field]=value
            provenance[field]='Open-Meteo weather model (matched hour)'
            known[field]=value
    for field, key in AIR_KEYS.items():
        if field=='PM2_5_ugm3':continue
        # Provider dust means atmospheric/Saharan dust, which may not match original Dust_ugm3.
        if field=='Dust_ugm3':
            obs[field] = None
            continue
        raw = airframe.loc[anchor,key] if anchor in airframe.index else None
        v = _value_micrograms(raw, airunits.get(key),co=(key=='carbon_monoxide'))
        obs[field]=v
        if v is not None:
            known[field]=v
            provenance[field]='Open-Meteo/CAMS modelled hourly'
    missing=[k for k in RAW if obs.get(k) is None]
    if missing:
        ref = reference if reference is not None else load_reference()
        for k in missing:
            value,meta=estimate_missing_value(k,known,lat,lon,anchor,ref)
            obs[k]=value
            known[k]=value
            provenance[k]='ESTIMATED from pre-2025 historical analogues'
    # Historical PM25 gaps are reconstructed using interpolation, *not* labelled as real sensor readings.
    prepared=build_features(obs,history,FEATURES)
    result={
        'features': prepared,
        'observation': obs,
        'provenance': provenance,
        'estimated_fields': missing,
        'modelled_pm25_history_hours':168-missing_hours,
        'recent_modelled_pm25_ugm3': [float(item['PM2_5_ugm3']) for item in history] + [float(pm)],
        'interpolated_pm25_history_hours':missing_hours,
        'anchor_time_ist':anchor.isoformat(),
        'target_time_ist':(anchor+timedelta(hours=1)).isoformat(),
        'site_coverage':nearest_training_site(lat,lon),
        'input_status':'EXPERIMENTAL: modelled data plus historical estimates; NOT live-sensor validated',
    }
    return result


def predict_xgboost(features, root=ROOT, session=None, api_url=None):
    """Prefer existing local saved bundle; otherwise call deployed model's /predict.

    Never use Open-Meteo's next-hour forecast to compute this XGBoost prediction.
    """
    root=Path(root)
    if set(features) != set(FEATURES) or len(features)!=32:
        raise InputUnavailable('XGBoost feature schema mismatch (32 saved feature names required)')
    filepaths=[root/'ml_artifacts'/'xgboost_advanced.joblib',
               root/'xgboost_advanced.joblib',root/'api'/'xgboost_advanced.joblib']
    for fp in filepaths:
        if fp.is_file():
            try:
                import joblib
                bundle=joblib.load(fp)
                names=list(bundle['features'])
                if len(names)!=32 or set(names)!=set(FEATURES):
                    raise InputUnavailable('Local model feature names differ from the trained project contract')
                matrix=pd.DataFrame([[features[k] for k in names]], columns=names)
                transformed=bundle['imputer'].transform(matrix).astype(np.float32)
                logpred=float(bundle['model'].predict(transformed)[0])
                pred=float(np.expm1(logpred))
                if not isfinite(pred):raise InputUnavailable('Model returned nonfinite prediction')
                return {'predicted_pm25_ugm3':max(0.,pred),'model':'XGBoost','execution':'local saved Joblib bundle'}
            except InputUnavailable:
                raise
            except Exception as exc:
                raise InputUnavailable(f'Local XGBoost model could not be loaded or evaluated ({type(exc).__name__})') from None
    base=(api_url or os.environ.get('XGBOOST_API_URL') or REMOTE_API_DEFAULT).rstrip('/')
    req=session or requests
    try:
        schema=req.get(base+'/features',timeout=(8,65))
        schema.raise_for_status()
        names=schema.json().get('required_features')
        if not isinstance(names,list) or len(names)!=32 or set(names)!=set(FEATURES):
            raise InputUnavailable('Deployed XGBoost feature list differs from the original 32-feature contract')
        resp=req.post(base+'/predict',json={'features':{key:float(features[key]) for key in names}}, timeout=(8,65))
        resp.raise_for_status()
        payload=resp.json()
        value=_safe_float(payload.get('predicted_pm25_ugm3'), minimum=0)
        if value is None:
            raise InputUnavailable('XGBoost API returned no valid PM2.5 prediction')
        return {'predicted_pm25_ugm3':value,'model':'XGBoost','execution':'deployed project XGBoost API'}
    except requests.Timeout:
        raise InputUnavailable('XGBoost API timed out; Render may be starting. The model has not returned a prediction.') from None
    except (requests.RequestException, ValueError) as exc:
        raise InputUnavailable(f'XGBoost API request failed ({type(exc).__name__}); no forecast was generated') from None


def experimental_prediction(lat, lon, session=None, reference=None, api_url=None, root=ROOT):
    air,weather=fetch_modelled_inputs(lat,lon,session=session)
    built=prepare_experimental_features(lat,lon,air,weather,reference=reference)
    inference=predict_xgboost(built['features'],root=root,session=session,api_url=api_url)
    return {**built,'inference':inference}
