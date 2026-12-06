"""Untrained, deterministic feature engineering with explicit history validation.
The trained XGBoost model uses 32 columns. This module never trains a model.
"""
from __future__ import annotations
from datetime import datetime,timedelta
from math import isfinite,pi,sin,cos,radians
import numpy as np

LAGS=(1,3,6,12,24,48,168)
WINDOWS=(6,24,168)
RAW=['Latitude','Longitude','Temp_2m_C','Humidity_Percent','Wind_Speed_10m_kmh',
     'Wind_Dir_10m','Precipitation_mm','Pressure_MSL_hPa','PM2_5_ugm3',
     'PM10_ugm3','CO_ugm3','NO2_ugm3','SO2_ugm3','O3_ugm3','Dust_ugm3']
ENGINEERED=['hour_sin','hour_cos','dow_sin','dow_cos','month_sin','wind_sin','wind_cos']
FEATURES=RAW+ENGINEERED+[f'pm25_lag_{v}' for v in LAGS]+[f'pm25_mean_{v}' for v in WINDOWS]
assert len(FEATURES)==32

def build_features(observation,history,model_feature_names):
    """observation: dict of 15 numbers plus Datetime; history: 168 pairs (datetime,pm25) oldest first.
    Exact hourly timestamps; no interpolation or fabricated lags.
    Returns a dict in the saved model's exact feature order.
    """
    missing=set(RAW+['Datetime'])-set(observation)
    if missing:raise ValueError('Missing required observation columns: '+', '.join(sorted(missing)))
    t=observation['Datetime']
    if isinstance(t,str):t=datetime.fromisoformat(t)
    if not isinstance(t,datetime):raise ValueError('Datetime must be ISO timestamp or datetime')
    if t.tzinfo is not None:raise ValueError('Pass station-local naive timestamp; do not mix timezones')
    if len(history)!=168:raise ValueError('Exactly 168 real preceding hourly PM2.5 measurements required')
    h=[]
    for i,row in enumerate(history):
        htime=row['Datetime']
        if isinstance(htime,str):htime=datetime.fromisoformat(htime)
        expected=t-timedelta(hours=168-i)
        if htime!=expected:raise ValueError(f'History row {i} timestamp mismatch; expected {expected.isoformat()}')
        val=float(row['PM2_5_ugm3'])
        if not isfinite(val) or val<0:raise ValueError('History contains invalid PM2.5')
        h.append(val)
    vals={k:float(observation[k]) for k in RAW}
    for k,v in vals.items():
        if not isfinite(v):raise ValueError('Nonfinite input: '+k)
    if not (-90<=vals['Latitude']<=90 and -180<=vals['Longitude']<=180):raise ValueError('Invalid coordinates')
    if vals['PM2_5_ugm3']<0:raise ValueError('Current PM2.5 cannot be negative')
    for p in ('PM10_ugm3','CO_ugm3','NO2_ugm3','SO2_ugm3','O3_ugm3','Dust_ugm3'):
        if vals[p]<0:raise ValueError('Pollutant cannot be negative: '+p)
    if vals['Precipitation_mm']<0:raise ValueError('Precipitation cannot be negative')
    if not (0<=vals['Humidity_Percent']<=100):raise ValueError('Humidity outside 0–100%')
    w=radians(vals['Wind_Dir_10m']);hr=t.hour;wd=t.weekday();mo=t.month
    vals.update({'hour_sin':sin(2*pi*hr/24),'hour_cos':cos(2*pi*hr/24),
                 'dow_sin':sin(2*pi*wd/7),'dow_cos':cos(2*pi*wd/7),
                 'month_sin':sin(2*pi*(mo-1)/12),
                 'wind_sin':sin(w),'wind_cos':cos(w)})
    for lag in LAGS: vals[f'pm25_lag_{lag}']=h[-lag]
    for window in WINDOWS:
        vals[f'pm25_mean_{window}']=float(np.mean(h[-(window-1):]+[vals['PM2_5_ugm3']]))
    requested=list(model_feature_names)
    if len(requested)!=32 or len(set(requested))!=32:raise ValueError('Invalid saved model schema')
    if set(requested)!=set(FEATURES):
        raise ValueError('Feature schema mismatch; model needs original training definitions')
    return {k:vals[k] for k in requested}
