"""Pure, dependency-light rules for the three stakeholder views.

Nothing here touches the network, a database or a model, so every rule can be
unit-tested. Values passed in are Open-Meteo/CAMS *modelled* concentrations
(ug/m3), not government sensor readings.

Category bands follow the CPCB National Air Quality Index breakpoints as the
project team understands them (PM2.5/PM10 24-hour; NO2, SO2; O3 and CO 8-hour).
They are used to label modelled values, not to issue an official AQI. Verify the
table against the official CPCB document before presenting it as authoritative.
"""
from __future__ import annotations

from math import isfinite

# ---------------------------------------------------------------------------
# Category bands
# ---------------------------------------------------------------------------
BAND_LABELS = ('Good', 'Satisfactory', 'Moderate', 'Poor', 'Very poor', 'Severe')

# Upper bounds (inclusive) of the first five bands; the sixth is open-ended.
# CO bounds are in mg/m3 in the official table, so CO values are divided by
# 1000 before comparison.
BREAKPOINTS = {
    'PM2.5': (30, 60, 90, 120, 250),
    'PM10': (50, 100, 250, 350, 430),
    'NO₂': (40, 80, 180, 280, 400),
    'SO₂': (40, 80, 380, 800, 1600),
    'O₃': (50, 100, 168, 208, 748),
    'CO': (1, 2, 10, 17, 34),
}
UNITS = {
    'PM2.5': 'µg/m³', 'PM10': 'µg/m³', 'NO₂': 'µg/m³', 'SO₂': 'µg/m³',
    'O₃': 'µg/m³', 'CO': 'µg/m³', 'Dust': 'µg/m³',
}
POLLUTANT_ORDER = ('PM2.5', 'PM10', 'NO₂', 'SO₂', 'O₃', 'CO', 'Dust')

# A location is called "polluted" for the citizen view when modelled PM2.5 is
# above this value (the upper edge of the Satisfactory band, which also equals
# the Indian 24-hour PM2.5 standard).
POLLUTED_PM25_THRESHOLD = 60.0


def _finite(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if isfinite(v) else None


def band(pollutant: str, value):
    """Return {'level': 0..5, 'label': str} or None when no band applies."""
    v = _finite(value)
    limits = BREAKPOINTS.get(pollutant)
    if v is None or limits is None or v < 0:
        return None
    if pollutant == 'CO':
        v = v / 1000.0
    level = len(limits)
    for i, upper in enumerate(limits):
        if v <= upper:
            level = i
            break
    return {'level': level, 'label': BAND_LABELS[level]}


def band_table(values: dict) -> dict:
    """Band information for every pollutant in `values` (None when no band)."""
    return {name: band(name, values.get(name)) for name in POLLUTANT_ORDER}


# ---------------------------------------------------------------------------
# Citizen verdict
# ---------------------------------------------------------------------------
def pm25_verdict(pm25) -> dict:
    """Two-state verdict used by the citizen view."""
    v = _finite(pm25)
    if v is None or v < 0:
        raise ValueError('PM2.5 value is unavailable, so no verdict can be given.')
    polluted = v > POLLUTED_PM25_THRESHOLD
    b = band('PM2.5', v)
    return {
        'verdict': 'polluted' if polluted else 'not_polluted',
        'headline': 'Polluted' if polluted else 'Not polluted',
        'pm25': round(v, 1),
        'band': b,
        'threshold': POLLUTED_PM25_THRESHOLD,
    }


# ---------------------------------------------------------------------------
# Government: priority (crowded) areas
# ---------------------------------------------------------------------------
# Fixed list chosen by the project team: large, dense metropolitan areas that
# coincide with sites in the model's training data. It is NOT computed from
# population-density data.
PRIORITY_AREAS = (
    {'id': 'delhi', 'name': 'Delhi', 'state': 'Delhi', 'lat': 28.6139, 'lon': 77.2090},
    {'id': 'mumbai', 'name': 'Mumbai', 'state': 'Maharashtra', 'lat': 19.0760, 'lon': 72.8777},
    {'id': 'kolkata', 'name': 'Kolkata', 'state': 'West Bengal', 'lat': 22.5726, 'lon': 88.3639},
    {'id': 'chennai', 'name': 'Chennai', 'state': 'Tamil Nadu', 'lat': 13.0827, 'lon': 80.2707},
    {'id': 'bengaluru', 'name': 'Bengaluru', 'state': 'Karnataka', 'lat': 12.9716, 'lon': 77.5946},
    {'id': 'hyderabad', 'name': 'Hyderabad', 'state': 'Telangana', 'lat': 17.3850, 'lon': 78.4867},
    {'id': 'ahmedabad', 'name': 'Ahmedabad', 'state': 'Gujarat', 'lat': 23.0225, 'lon': 72.5714},
    {'id': 'lucknow', 'name': 'Lucknow', 'state': 'Uttar Pradesh', 'lat': 26.8467, 'lon': 80.9462},
    {'id': 'patna', 'name': 'Patna', 'state': 'Bihar', 'lat': 25.5941, 'lon': 85.1376},
    {'id': 'jaipur', 'name': 'Jaipur', 'state': 'Rajasthan', 'lat': 26.9124, 'lon': 75.7873},
    {'id': 'gurugram', 'name': 'Gurugram', 'state': 'Haryana', 'lat': 28.4595, 'lon': 77.0266},
    {'id': 'bhopal', 'name': 'Bhopal', 'state': 'Madhya Pradesh', 'lat': 23.2599, 'lon': 77.4126},
    {'id': 'chandigarh', 'name': 'Chandigarh', 'state': 'Chandigarh', 'lat': 30.7333, 'lon': 76.7794},
    {'id': 'visakhapatnam', 'name': 'Visakhapatnam', 'state': 'Andhra Pradesh', 'lat': 17.6868, 'lon': 83.2185},
)

# Rough bounding box of India, used to reject map clicks far outside the
# country (the project's data and coverage rules are India-specific).
INDIA_BOUNDS = {'lat_min': 6.0, 'lat_max': 37.5, 'lon_min': 68.0, 'lon_max': 97.5}


def inside_india_box(lat, lon) -> bool:
    la, lo = _finite(lat), _finite(lon)
    if la is None or lo is None:
        return False
    b = INDIA_BOUNDS
    return b['lat_min'] <= la <= b['lat_max'] and b['lon_min'] <= lo <= b['lon_max']


# ---------------------------------------------------------------------------
# Government: possible-cause indicators
# ---------------------------------------------------------------------------
CAVEAT = ('Pattern-based indicator from modelled concentrations. It suggests where '
          'to look first; it does not confirm a cause.')


def _fmt(v, unit='µg/m³'):
    return f'{v:,.0f} {unit}' if v >= 10 else f'{v:,.1f} {unit}'


def possible_indicators(values: dict, weather: dict | None = None) -> list[dict]:
    """Rule-based hints about which source type matches the pollutant pattern.

    values:  {'PM2.5': .., 'PM10': .., 'NO₂': .., 'SO₂': .., 'O₃': .., 'CO': .., 'Dust': ..}
    weather: optional {'wind_speed_kmh': .., 'precipitation_mm': ..}
    Returns a list of {'id','title','strength','evidence':[..],'caveat'}.
    An empty-pattern result is a single 'none' item, never an invented cause.
    """
    v = {k: _finite(values.get(k)) for k in POLLUTANT_ORDER}
    w = weather or {}
    wind = _finite(w.get('wind_speed_kmh'))
    rain = _finite(w.get('precipitation_mm'))
    found: list[dict] = []

    def lvl(name):
        b = band(name, v.get(name))
        return -1 if b is None else b['level']

    # Vehicles and other combustion: nitrogen dioxide with carbon monoxide.
    if lvl('NO₂') >= 1 and lvl('CO') >= 1:
        evidence = [f"NO₂ is {_fmt(v['NO₂'])} ({band('NO₂', v['NO₂'])['label'].lower()})",
                    f"CO is {_fmt(v['CO'])} ({band('CO', v['CO'])['label'].lower()})"]
        found.append({'id': 'traffic', 'title': 'Vehicle and fuel-combustion emissions',
                      'strength': 'strong' if lvl('NO₂') >= 2 and lvl('CO') >= 2 else 'moderate',
                      'evidence': evidence})
    elif lvl('NO₂') >= 2:
        found.append({'id': 'traffic', 'title': 'Vehicle and fuel-combustion emissions',
                      'strength': 'moderate',
                      'evidence': [f"NO₂ is {_fmt(v['NO₂'])} ({band('NO₂', v['NO₂'])['label'].lower()}) while CO is not elevated"]})

    # Industrial and coal or oil burning: sulphur dioxide.
    if lvl('SO₂') >= 1:
        found.append({'id': 'industry', 'title': 'Industrial, coal or oil burning',
                      'strength': 'strong' if lvl('SO₂') >= 2 else 'moderate',
                      'evidence': [f"SO₂ is {_fmt(v['SO₂'])} ({band('SO₂', v['SO₂'])['label'].lower()})"]})

    pm25, pm10, dust = v['PM2.5'], v['PM10'], v['Dust']
    ratio = (pm10 / pm25) if (pm25 and pm10 and pm25 > 0) else None

    # Coarse dust: PM10 far above PM2.5, or a high dust reading.
    coarse = []
    if pm10 is not None and pm10 >= 100 and ratio is not None and ratio >= 2.0:
        coarse.append(f'PM10 ({_fmt(pm10)}) is {ratio:.1f} times PM2.5 ({_fmt(pm25)})')
    if dust is not None and dust >= 50:
        coarse.append(f'Dust is {_fmt(dust)}')
    if coarse:
        found.append({'id': 'dust', 'title': 'Road, construction or wind-blown dust',
                      'strength': 'strong' if len(coarse) == 2 else 'moderate', 'evidence': coarse})

    # Fine-particle combustion: high PM2.5 with fine particles dominating.
    if lvl('PM2.5') >= 2 and ratio is not None and ratio <= 1.8:
        found.append({'id': 'fine', 'title': 'Burning of biomass or waste, or secondary particles',
                      'strength': 'strong' if lvl('PM2.5') >= 3 else 'moderate',
                      'evidence': [f"PM2.5 is {_fmt(pm25)} ({band('PM2.5', pm25)['label'].lower()})",
                                   f'PM10 is only {ratio:.1f} times PM2.5, so fine particles dominate']})

    # Photochemical ozone.
    if lvl('O₃') >= 2:
        found.append({'id': 'ozone', 'title': 'Sunlight-driven ozone formation',
                      'strength': 'strong' if lvl('O₃') >= 3 else 'moderate',
                      'evidence': [f"O₃ is {_fmt(v['O₃'])} ({band('O₃', v['O₃'])['label'].lower()})"]})

    # Weather that traps pollution.
    if lvl('PM2.5') >= 2 and wind is not None and wind < 5:
        found.append({'id': 'stagnation', 'title': 'Weak wind holding pollution in place',
                      'strength': 'moderate',
                      'evidence': [f'Wind is {wind:.1f} km/h while PM2.5 is {_fmt(pm25)}']})

    if rain is not None and rain >= 0.5 and found:
        for item in found:
            item['evidence'].append(f'Rain ({rain:.1f} mm) may lower levels in the coming hours')

    if not found:
        return [{'id': 'none', 'title': 'No clear source pattern',
                 'strength': 'none',
                 'evidence': ['No pollutant combination matches a source rule at this hour'],
                 'caveat': CAVEAT}]
    for item in found:
        item['caveat'] = CAVEAT
    order = {'strong': 0, 'moderate': 1}
    found.sort(key=lambda i: order.get(i['strength'], 2))
    return found


# ---------------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------------
def rank_by_pm25(rows: list[dict]) -> list[dict]:
    """Highest PM2.5 first; locations without a value go last."""
    return sorted(rows, key=lambda r: (_finite(r.get('pm25')) is None,
                                       -(_finite(r.get('pm25')) or 0.0)))


__all__ = ['band', 'band_table', 'pm25_verdict', 'possible_indicators', 'rank_by_pm25',
           'inside_india_box', 'PRIORITY_AREAS', 'POLLUTANT_ORDER', 'UNITS', 'BAND_LABELS',
           'POLLUTED_PM25_THRESHOLD']
