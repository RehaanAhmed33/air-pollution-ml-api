"""Pure, dependency-light rules for government environmental screening.

Nothing here touches the network, a database or a model, so every rule can be
unit-tested. Values passed in are Open-Meteo/CAMS *modelled* concentrations
(ug/m3), not government sensor readings.

The CPCB PM2.5 category breakpoints apply to 24-hour average concentrations.
Other pollutant categories have their own averaging periods (24/8 hours).
Single-hour modelled readings must NEVER be assigned official CPCB bands.
Government possible-source hints use separate, explicitly exploratory screening
rules that are not CPCB thresholds or proven emissions diagnoses.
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

# Civilian screening comparison for a **complete 24-hour mean only**.
# This is not a complete multi-pollutant AQI or health-safety judgment.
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
def pm25_verdict(pm25_24h_mean) -> dict:
    """Classify a *previously validated* 24-hour PM2.5 mean, never an hourly value.

    Use `web_service.pm25_24h_summary` to validate the actual hourly series.
    This low-level function assumes its caller already has a 24-hour mean.
    """
    v = _finite(pm25_24h_mean)
    if v is None or v < 0:
        raise ValueError('A valid 24-hour PM2.5 mean is required for the category.')
    polluted = v > POLLUTED_PM25_THRESHOLD
    b = band('PM2.5', v)
    return {
        'verdict': 'polluted' if polluted else 'not_polluted',
        'headline': b['label'],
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
CAVEAT = ('Exploratory source-pattern hint using modelled single-hour values. '
          'Thresholds are project screening rules, NOT CPCB category cutoffs, '
          'and the pattern does not confirm an emission source.')

# Screening-only triggers for a 1-hour modelled value; not health standards,
# not official NAQI categories, and not a trained causal source model.
SCREENING_THRESHOLDS = {
    'CO': 1500.0, 'NO₂': 80.0, 'SO₂': 80.0, 'O₃': 100.0,
    'PM2.5': 90.0, 'PM10': 100.0, 'Dust': 50.0,
}


def _fmt(v, unit='µg/m³'):
    return f'{v:,.0f} {unit}' if v >= 10 else f'{v:,.1f} {unit}'


def possible_indicators(values: dict, weather: dict | None = None) -> list[dict]:
    """Return potential contributors, NOT confirmed causes or CPCB categories.

    `weather` can include shortwave_radiation_wm2, measured/modelled for the
    current hour. Ozone photochemistry is only suggested when radiation is
    supplied and elevated; hour-of-day alone is not proof of strong sun.
    """
    v = {k: _finite(values.get(k)) for k in POLLUTANT_ORDER}
    w = weather or {}
    wind = _finite(w.get('wind_speed_kmh'))
    rain = _finite(w.get('precipitation_mm'))
    sunshine = _finite(w.get('shortwave_radiation_wm2'))
    found: list[dict] = []

    def high(key):
        return (v[key] is not None and v[key] >= SCREENING_THRESHOLDS[key])

    def item(id_, title, strength, evidence):
        found.append({'id': id_, 'title': title, 'strength': strength,
                      'evidence': evidence, 'caveat': CAVEAT})

    if high('NO₂') and high('CO'):
        item('traffic', 'Traffic or combustion activity', 'strong',
             [f"NO₂ {_fmt(v['NO₂'])} and CO {_fmt(v['CO'])} meet exploratory screening triggers",
              'Other combustion sources may create the same combination'])
    elif high('NO₂'):
        item('traffic', 'Traffic or combustion activity', 'moderate',
             [f"NO₂ {_fmt(v['NO₂'])} meets an exploratory screening trigger",
              'NO₂ alone cannot identify the source'])

    if high('SO₂'):
        item('industry', 'Industrial or fuel-burning emissions', 'moderate',
             [f"SO₂ {_fmt(v['SO₂'])} meets an exploratory screening trigger"])

    pm25, pm10, dust = v['PM2.5'], v['PM10'], v['Dust']
    ratio = (pm10 / pm25) if (pm25 is not None and pm10 is not None and pm25 > 0) else None
    coarse = []
    if high('PM10') and ratio is not None and ratio >= 2.0:
        coarse.append(f'PM10 ({_fmt(pm10)}) is {ratio:.1f}× PM2.5 ({_fmt(pm25)})')
    if high('Dust'):
        coarse.append(f'Dust is {_fmt(dust)}')
    if coarse:
        item('dust', 'Road, construction or wind-blown dust',
             'strong' if len(coarse) == 2 else 'moderate', coarse)

    if high('PM2.5') and ratio is not None and ratio <= 1.8:
        item('fine', 'Fine particles from combustion or secondary formation', 'moderate',
             [f"PM2.5 is {_fmt(pm25)} and PM10/PM2.5 ratio is {ratio:.1f}",
              'This ratio does not distinguish between different fine-particle sources'])

    if high('O₃') and sunshine is not None and sunshine >= 300:
        item('ozone', 'Possible sunlight-driven ozone formation', 'moderate',
             [f"O₃ is {_fmt(v['O₃'])}, shortwave radiation is {sunshine:.0f} W/m²"])

    if high('PM2.5') and wind is not None and wind < 5:
        item('stagnation', 'Weak wind may reduce dispersion', 'moderate',
             [f"Wind is {wind:.1f} km/h while PM2.5 is {_fmt(pm25)}"])

    if rain is not None and rain >= 0.5 and found:
        for entry in found:
            entry['evidence'].append(f'Rain ({rain:.1f} mm) may change concentrations')

    if not found:
        return [{'id': 'none', 'title': 'No matching source indicators',
                 'strength': 'none',
                 'evidence': ['No combination met the project screening rules at this hour'],
                 'caveat': CAVEAT}]
    found.sort(key=lambda e: 0 if e['strength'] == 'strong' else 1)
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
           'POLLUTED_PM25_THRESHOLD', 'SCREENING_THRESHOLDS']
