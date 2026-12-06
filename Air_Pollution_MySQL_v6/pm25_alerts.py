"""Experimental relative PM2.5 alert based on past *modelled* concentrations.

This is a relative-to-recent-history heuristic, not an Indian AQI health category,
probability, verified environmental event, or the project's historical anomaly
classifier. It never consumes next-hour measurements or forecasts as history.
"""
from __future__ import annotations

from math import isfinite
from statistics import median


def _quantile_sorted(sorted_values, fraction):
    """Linear-interpolated quantile for a non-empty sorted numeric sequence."""
    index = (len(sorted_values) - 1) * fraction
    low, high = int(index), min(int(index) + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (index - low)


def assess_next_hour_pm25(predicted, current, past_hourly):
    """Flag whether the XGBoost PM2.5 prediction is unusual vs past modelled hours.

    `past_hourly` contains only current/past hourly PM2.5 for the chosen location,
    in chronological order, including the current hour. Invalid/nonfinite input
    or fewer than 24 complete values means no alert can be established.
    Returns a display-oriented dict. No claim of field-validated forecasting.
    """
    try:
        forecast, now = float(predicted), float(current)
    except (TypeError, ValueError):
        raise ValueError('Predicted and current PM2.5 must be numeric') from None
    if not (isfinite(forecast) and isfinite(now) and forecast >= 0 and now >= 0):
        raise ValueError('Predicted and current PM2.5 must be finite and nonnegative')

    try:
        reference = [float(x) for x in past_hourly]
    except (TypeError, ValueError):
        raise ValueError('Invalid past-hour PM2.5 reference') from None
    if len(reference) < 24 or any(not isfinite(x) or x < 0 for x in reference):
        raise ValueError('At least 24 complete nonnegative past hourly PM2.5 values are required')
    if abs(reference[-1] - now) > 0.001:
        raise ValueError('The most recent reference value must match the current PM2.5 input')

    ordered = sorted(reference)
    typical = float(median(ordered))
    upper = float(_quantile_sorted(ordered, 0.90))
    differences = [abs(reference[i] - reference[i - 1]) for i in range(1, len(reference))]
    typical_hourly_change = float(median(differences))
    # A material increase must exceed ordinary hourly variation and a small
    # absolute floor. These are project display heuristics, NOT AQI thresholds.
    material_change = max(5.0, 2.0 * typical_hourly_change)
    meaningful_above_typical = max(5.0, 0.15 * typical)
    delta = forecast - now
    high_relative = forecast > upper and forecast >= typical + meaningful_above_typical
    rising = delta >= material_change
    falling = delta <= -material_change

    if high_relative and rising:
        status = 'Possible unusual PM2.5 increase'
        detail = 'The XGBoost forecast is rising and exceeds the recent modelled range.'
        category = 'watch'
    elif high_relative and falling:
        status = 'Higher than recent usual, but decreasing'
        detail = 'The forecast remains high relative to recent modelled hours even though it is falling.'
        category = 'watch'
    elif high_relative:
        status = 'Higher than recent usual'
        detail = 'The forecast exceeds the recent modelled range, without a large predicted hourly increase.'
        category = 'watch'
    elif rising:
        status = 'PM2.5 expected to increase'
        detail = 'The predicted rise is notable, but the forecast is not unusually high relative to the past modelled week.'
        category = 'change'
    elif falling:
        status = 'PM2.5 expected to decrease'
        detail = 'The model predicts a notable decrease, without an unusually high next-hour level.'
        category = 'change'
    else:
        status = 'No unusual increase detected'
        detail = 'No unusually high next-hour concentration or large increase was flagged by this relative comparison.'
        category = 'ordinary'

    higher_than_percent = 100 * sum(v < forecast for v in reference) / len(reference)
    return {
        'status': status,
        'detail': detail,
        'category': category,
        'predicted': forecast,
        'current': now,
        'delta': delta,
        'median': typical,
        'upper_90th': upper,
        'higher_than_percent': higher_than_percent,
        'hourly_change_threshold': material_change,
        'is_relative_high': high_relative,
        'is_notable_rise': rising,
        'reference_hours': len(reference),
        'source': 'Past Open-Meteo/CAMS modelled PM2.5 (not verified station data)',
    }
