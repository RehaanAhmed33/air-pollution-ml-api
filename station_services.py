"""Location/meteorology services. Providers are optional and failure-safe.
No source here provides guaranteed contiguous PM2.5 sensor history.
"""
from __future__ import annotations
from datetime import datetime
from math import asin,cos,radians,sin,sqrt
import os
from pathlib import Path
import numpy as np
import pandas as pd
import requests

WEATHER_URL='https://api.open-meteo.com/v1/forecast'
OPENAQ_URL='https://api.openaq.org/v3'
WEATHER_COLUMNS = {
 'temperature_2m': ('Temp_2m_C','°C'),
 'relative_humidity_2m': ('Humidity_Percent','%'),
 'wind_speed_10m': ('Wind_Speed_10m_kmh','km/h'),
 'wind_direction_10m': ('Wind_Dir_10m','°'),
 'precipitation': ('Precipitation_mm','mm'),
 'pressure_msl': ('Pressure_MSL_hPa','hPa'),
}

def distance_km(lat1,lon1,lat2,lon2):
    x,y=radians(lat2-lat1),radians(lon2-lon1)
    a=sin(x/2)**2+cos(radians(lat1))*cos(radians(lat2))*sin(y/2)**2
    return 6371.0088*2*asin(min(1,sqrt(a)))

def nearest_training_location(lat,lon,catalog_path):
    path=Path(catalog_path)
    if not path.is_file():raise ValueError('Training location catalogue not created; run evaluate_saved_results.py')
    d=pd.read_csv(path)
    if d.empty:raise ValueError('Empty training location catalogue')
    d=d.dropna(subset=['Latitude','Longitude'])
    if d.empty:raise ValueError('No usable training locations')
    d['distance_km']=[distance_km(lat,lon,float(a),float(b)) for a,b in zip(d['Latitude'],d['Longitude'])]
    nearest=d.sort_values('distance_km').iloc[0]
    return {'latitude':float(nearest.Latitude),'longitude':float(nearest.Longitude),
            'distance_km':round(float(nearest.distance_km),2),
            'within_50km':bool(nearest.distance_km<=50),
            'label':'Historical training coordinate, NOT verified as a CPCB station'}

def fetch_weather(lat,lon,timeout=(4,12)):
    if not (-90<=lat<=90 and -180<=lon<=180):raise ValueError('Invalid coordinates')
    params={'latitude':lat,'longitude':lon,'current':','.join((*WEATHER_COLUMNS, 'shortwave_radiation')), 
            'wind_speed_unit':'kmh','temperature_unit':'celsius','precipitation_unit':'mm',
            'timezone':'Asia/Kolkata'}
    try:
        r=requests.get(WEATHER_URL,params=params,timeout=timeout)
        r.raise_for_status()
        payload=r.json()
    except (requests.RequestException,ValueError) as ex:
        raise RuntimeError('Open-Meteo weather request failed: '+str(ex)) from ex
    cur=payload.get('current') or {}
    units=payload.get('current_units') or {}
    output={}
    for provider_key,(target,unit) in WEATHER_COLUMNS.items():
        raw=cur.get(provider_key)
        if raw is None or not np.isfinite(float(raw)):
            raise ValueError('Weather missing required variable: '+provider_key)
        observed_unit=str(units.get(provider_key,''))
        # Open-Meteo uses 'km/h' and '°' for requested units.
        if observed_unit != unit:
            raise ValueError(f'Weather unit mismatch: {provider_key}={observed_unit!r}, expected {unit!r}')
        output[target]=float(raw)
    # Optional solar context: needed before suggesting sunlight-driven ozone
    # formation. Its absence must never cause the weather endpoint to fail.
    solar=cur.get('shortwave_radiation')
    try:
        if solar is not None and str(units.get('shortwave_radiation','')).strip() in ('W/m²','W/m2') and np.isfinite(float(solar)):
            output['Shortwave_Radiation_Wm2']=max(0.0,float(solar))
    except (TypeError,ValueError):
        pass
    timestamp=cur.get('time')
    if not timestamp:raise ValueError('Weather timestamp absent')
    try:datetime.fromisoformat(timestamp)
    except ValueError as ex:raise ValueError('Weather timestamp invalid') from ex
    return {'source':'Open-Meteo model/analysis (not an on-site sensor)',
            'time_ist':timestamp,'latitude':payload.get('latitude'),
            'longitude':payload.get('longitude'),'values':output,
            'units':{t:u for t,u in WEATHER_COLUMNS.values()}}

def fetch_nearby_openaq(lat,lon,api_key=None,radius_km=20,limit=20,timeout=(4,12)):
    """OpenAQ reports listed locations/providers; this does NOT certify CPCB ownership."""
    api_key=api_key or os.getenv('OPENAQ_API_KEY')
    if not api_key:raise ValueError('OPENAQ_API_KEY is not configured; station lookup unavailable')
    radius_m=round(min(max(radius_km,0.1),25)*1000)
    params={'coordinates':f'{lat},{lon}','radius':radius_m,'limit':min(limit,100)}
    try:
        r=requests.get(OPENAQ_URL+'/locations',params=params,
                       headers={'X-API-Key':api_key},timeout=timeout)
        r.raise_for_status();payload=r.json()
    except (requests.RequestException,ValueError) as ex:
        raise RuntimeError('OpenAQ station lookup failed: '+str(ex)) from ex
    result=[]
    for item in payload.get('results') or []:
        c=item.get('coordinates') or {}
        if c.get('latitude') is None or c.get('longitude') is None:continue
        d=distance_km(lat,lon,c['latitude'],c['longitude'])
        result.append({'id':item.get('id'),'name':item.get('name'),
                       'lat':float(c['latitude']),'lon':float(c['longitude']),
                       'distance_km':round(d,2),'is_mobile':item.get('isMobile'),
                       'provider':(item.get('provider') or {}).get('name'),
                       'source':'OpenAQ listed monitoring location (provider confirmation required)'})
    return sorted(result,key=lambda x:x['distance_km'])

def fetch_latest_openaq(location_id, api_key=None, timeout=(4,12)):
    """Fetch latest OpenAQ sensor values for display only, not direct model inputs."""
    api_key=api_key or os.getenv('OPENAQ_API_KEY')
    if not api_key: raise ValueError('OPENAQ_API_KEY missing')
    if not str(location_id).isdigit(): raise ValueError('Invalid OpenAQ location ID')
    headers={'X-API-Key':api_key}
    try:
        meta=requests.get(OPENAQ_URL+f'/locations/{location_id}',headers=headers,timeout=timeout)
        latest=requests.get(OPENAQ_URL+f'/locations/{location_id}/latest',headers=headers,timeout=timeout)
        meta.raise_for_status();latest.raise_for_status()
        loc=(meta.json().get('results') or [])[0]
        records=latest.json().get('results') or []
    except (requests.RequestException,ValueError,IndexError,TypeError) as ex:
        raise RuntimeError('OpenAQ station readings could not be retrieved') from ex
    sensors={s.get('id'):s.get('parameter') or {} for s in loc.get('sensors') or []}
    readings=[]
    for rec in records:
        param=sensors.get(rec.get('sensorsId'),{})
        readings.append({'parameter':param.get('name') or param.get('displayName'),
                         'value':rec.get('value'),'unit':param.get('units'),
                         'datetime_utc':(rec.get('datetime') or {}).get('utc'),
                         'source':'OpenAQ reported latest; averaging period NOT verified for XGBoost'})
    return readings
