"""Display-only pollutant sources for the Air Pollution Intelligence Platform.

The CPCB-sourced data.gov.in feed returns summary observations, not verified
contiguous one-hour station history. Open-Meteo returns modelled concentrations.
NEITHER source is automatically approved for model feature engineering.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from math import isfinite
import os
import re

import requests

from station_services import distance_km

CPCB_URL = "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

POLLUTANT_NAMES = {
    "PM2.5": "PM2_5_ugm3",
    "PM2_5": "PM2_5_ugm3",
    "PM25": "PM2_5_ugm3",
    "PM10": "PM10_ugm3",
    "CO": "CO_ugm3",
    "NO2": "NO2_ugm3",
    "SO2": "SO2_ugm3",
    "O3": "O3_ugm3",
    "OZONE": "O3_ugm3",
}
MODELLED_NAMES = {
    "pm2_5": "PM2_5_ugm3",
    "pm10": "PM10_ugm3",
    "carbon_monoxide": "CO_ugm3",
    "nitrogen_dioxide": "NO2_ugm3",
    "sulphur_dioxide": "SO2_ugm3",
    "ozone": "O3_ugm3",
    "dust": "Dust_ugm3",
}


def cpcb_api_key():
    return os.getenv("DATA_GOV_IN_API_KEY", "").strip() or os.getenv("DATAGOV_API_KEY", "").strip()


def _as_number(value):
    try:
        x = float(str(value).strip())
        return x if isfinite(x) else None
    except (ValueError, TypeError):
        return None


def _unit_conversion(value, unit, pollutant):
    """Convert a concentration to ug/m3 *only* where the conversion is exact.

    Returns (converted, status). Status says nothing about averaging period.
    Never interpret an AQI index as a concentration.
    """
    raw = _as_number(value)
    if raw is None or raw < 0:
        return None, "invalid_or_missing_value"
    u = re.sub(r"\s+", "", str(unit or "").lower())
    u = u.replace("µ", "u").replace("μ", "u").replace("³", "3").replace("^3", "3")
    if u in ("ug/m3", "ugm-3"):
        return round(raw, 6), "concentration_unit_compatible"
    if pollutant == "CO_ugm3" and u in ("mg/m3", "mgm-3"):
        return round(raw * 1000, 6), "CO_mg_to_ug_conversion"
    return None, "unit_unknown_or_incompatible"


def _parse_timestamp(value):
    """Retain the source time unaltered; do NOT silently assume its timezone."""
    if not value:
        return None
    text = str(value).strip()
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        pass
    for fmt in ("%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M",
                "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _timestamp_sort_key(value):
    dt = _parse_timestamp(value)
    if dt is None:
        return ""
    # Sort within each station/parameter. Source generally reports local time
    # without timezone; do not compare it with a different provider's UTC times.
    return dt.isoformat()


def normalize_cpcb_records(records, latitude, longitude, radius_km=25, limit=12):
    """Group data.gov.in records by station coordinate and attach raw provenance.

    The OGD publication is CPCB-sourced; the individual station's operator
    must still be independently confirmed. An average period is NOT guaranteed.
    """
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Invalid latitude or longitude")
    if not (0 < radius_km <= 100):
        raise ValueError("radius_km must be between 0 and 100")
    groups = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        la, lo = _as_number(record.get("latitude")), _as_number(record.get("longitude"))
        if la is None or lo is None or not (-90 <= la <= 90 and -180 <= lo <= 180):
            continue
        km = distance_km(latitude, longitude, la, lo)
        if km > radius_km:
            continue
        name = str(record.get("station") or "").strip()
        if not name:
            continue
        city = str(record.get("city") or "").strip()
        state = str(record.get("state") or "").strip()
        key = (state.casefold(), city.casefold(), name.casefold(), round(la, 5), round(lo, 5))
        if key not in groups:
            groups[key] = {
                "id": "|".join(map(str, key)), "name": name, "city": city, "state": state,
                "latitude": la, "longitude": lo, "distance_km": round(km, 2),
                "source": "OGD India CPCB-sourced summary feed",
                "station_operator_verified": False,
                "measurements": {},
            }
        pollutant_raw = str(record.get("pollutant_id") or "").strip().upper().replace(" ", "")
        feature = POLLUTANT_NAMES.get(pollutant_raw)
        if not feature:
            continue
        raw_unit = str(record.get("pollutant_unit") or "").strip()
        raw_value = record.get("pollutant_avg")
        converted, status = _unit_conversion(raw_value, raw_unit, feature)
        timestamp = str(record.get("last_update") or "").strip()
        item = {
            "pollutant": feature,
            "raw_value": raw_value,
            "raw_unit": raw_unit or "unknown",
            "value_ugm3": converted,
            "unit_status": status,
            "reported_at": timestamp or None,
            "timestamp_parseable": _parse_timestamp(timestamp) is not None,
            "averaging_period": "unverified_summary",
            "source": "CPCB-sourced data.gov.in OGD",
            "forecast_eligible": False,
        }
        existing = groups[key]["measurements"].get(feature)
        if existing is None or _timestamp_sort_key(timestamp) > _timestamp_sort_key(existing["reported_at"]):
            groups[key]["measurements"][feature] = item

    result = sorted(groups.values(), key=lambda s: s["distance_km"])
    return result[:limit]


def fetch_cpcb_nearby(latitude, longitude, api_key=None, radius_km=25,
                      limit=12, page_size=1000, max_pages=15, timeout=(4, 12)):
    """Fetch paginated OGD summaries. Never returns partial results as complete.

    API key is sent in query params, so network exceptions are deliberately
    sanitized to avoid printing it in an exception URL.
    """
    api_key = (api_key or cpcb_api_key()).strip()
    if not api_key:
        raise ValueError("DATA_GOV_IN_API_KEY is not configured")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Invalid latitude or longitude")
    if not (0 < radius_km <= 100):
        raise ValueError("Invalid search radius")

    records = []
    finished = False
    for page in range(max_pages):
        params = {
            "api-key": api_key, "format": "json",
            "offset": len(records), "limit": page_size,
        }
        try:
            response = requests.get(CPCB_URL, params=params, timeout=timeout)
            response.raise_for_status()
            payload = response.json()
        except requests.Timeout as exc:
            raise RuntimeError("CPCB/OGD service timed out; no live station results available") from None
        except requests.RequestException as exc:
            raise RuntimeError(
                f"CPCB/OGD service error ({type(exc).__name__}); check connectivity/key"
            ) from None
        except ValueError:
            raise RuntimeError("CPCB/OGD returned invalid JSON") from None
        if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
            raise RuntimeError("CPCB/OGD response does not contain a valid records list")
        batch = payload["records"]
        records.extend(batch)
        total = _as_number(payload.get("total"))
        if total is not None:
            if len(records) >= total:
                finished = True
                break
            if len(batch) == 0:
                raise RuntimeError("CPCB/OGD pagination ended before reported total")
        elif len(batch) < page_size:
            finished = True
            break
        if not batch:
            finished = True
            break
    if not finished:
        raise RuntimeError("CPCB/OGD dataset exceeded safe page limit; refusing incomplete station lookup")
    return normalize_cpcb_records(records, latitude, longitude,
                                  radius_km=radius_km, limit=limit)


def fetch_modelled_air_quality(latitude, longitude, timeout=(4, 12)):
    """Display-only CAMS air-quality estimates; never called sensor readings."""
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("Invalid latitude or longitude")
    params = {
        "latitude": latitude, "longitude": longitude,
        "current": ",".join(MODELLED_NAMES),
        "timezone": "Asia/Kolkata",
    }
    try:
        response = requests.get(AIR_QUALITY_URL, params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.Timeout:
        raise RuntimeError("Open-Meteo air-quality service timed out") from None
    except requests.RequestException:
        raise RuntimeError("Open-Meteo air-quality service unavailable") from None
    except ValueError:
        raise RuntimeError("Open-Meteo returned invalid air-quality JSON") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("current"), dict):
        raise RuntimeError("Open-Meteo air-quality response is missing current values")
    current = payload["current"]
    units = payload.get("current_units") or {}
    readings = []
    for key, feature in MODELLED_NAMES.items():
        raw = current.get(key)
        if raw is None:
            continue
        value, status = _unit_conversion(raw, units.get(key), feature)
        readings.append({
            "pollutant": feature, "raw_value": raw, "raw_unit": units.get(key),
            "value_ugm3": value, "unit_status": status,
            "reported_at": current.get("time"),
            "averaging_period": "model_instantaneous_estimate",
            "source": "Open-Meteo CAMS model (not a monitoring station)",
            "forecast_eligible": False,
        })
    return {
        "source": "Open-Meteo CAMS model — NOT a station measurement",
        "timestamp_ist": current.get("time"),
        "grid_latitude": payload.get("latitude"),
        "grid_longitude": payload.get("longitude"),
        "measurements": readings,
        "forecast_use": "DISPLAY_ONLY",
    }
