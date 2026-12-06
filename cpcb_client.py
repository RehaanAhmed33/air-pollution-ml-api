"""CPCB / data.gov.in live snapshot client.

Public API documentation:
https://www.data.gov.in/resource/real-time-air-quality-index-various-locations

This resource returns recent station/pollutant summaries, not guaranteed raw
hourly observations or an arbitrary historical interval.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import os

import numpy as np
import pandas as pd
import requests

API_URL = "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69"
IST = ZoneInfo("Asia/Kolkata")
STATION_ID_COLUMNS = ["state", "city", "station"]
HISTORY_KEYS = STATION_ID_COLUMNS + ["pollutant_id", "last_update"]
DISPLAY_FIELDS = [
    "country", "state", "city", "station", "latitude", "longitude",
    "pollutant_id", "pollutant_min", "pollutant_max", "pollutant_avg",
    "pollutant_unit", "last_update"
]

class CPCBError(RuntimeError):
    """Safe error message for API failures (does not expose credentials)."""


def ist_now_naive():
    return datetime.now(IST).replace(tzinfo=None)


def parse_ist_timestamps(values):
    """Parse source timestamps interpreted as local India time."""
    strings = pd.Series(values).astype("string").str.strip()
    parsed = pd.Series(pd.NaT, index=strings.index, dtype="datetime64[ns]")
    for fmt in ("%d-%m-%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M", "%Y-%m-%d %H:%M"):
        parsed = parsed.fillna(pd.to_datetime(strings, format=fmt, errors="coerce"))
    return parsed


def normalize(records):
    if not records:
        return pd.DataFrame(columns=DISPLAY_FIELDS)

    df = pd.DataFrame(records)
    df = df.rename(columns={
        "min_value": "pollutant_min", "max_value": "pollutant_max",
        "avg_value": "pollutant_avg",
        "unit": "pollutant_unit",
    })
    for name in DISPLAY_FIELDS:
        if name not in df.columns:
            df[name] = np.nan if name in {"latitude", "longitude", "pollutant_min", "pollutant_max", "pollutant_avg"} else ""

    for name in ["latitude", "longitude", "pollutant_min", "pollutant_max", "pollutant_avg"]:
        df[name] = pd.to_numeric(df[name].replace({"NA": None, "-": None, "": None}), errors="coerce")

    for name in ["country", "state", "city", "station", "pollutant_id", "pollutant_unit"]:
        df[name] = df[name].fillna("").astype(str).str.strip()

    df["last_update"] = parse_ist_timestamps(df["last_update"])
    # One record for each pollutant at a station, latest supplied timestamp wins.
    df = df.sort_values("last_update", na_position="first").drop_duplicates(
        STATION_ID_COLUMNS + ["pollutant_id"], keep="last"
    ).reset_index(drop=True)
    return df[DISPLAY_FIELDS]


def fetch_cpcb(api_key, *, city="", state="", nationwide=False, page_size=1000, max_pages=20, request_get=None):
    """Return (normalized DataFrame, complete, pages_fetched).

    Uses official data.gov.in resource pagination. Requires user's own key.
    By default a city is mandatory to avoid large national requests; setting
    nationwide=True intentionally fetches all India up to max_pages.
    """
    key = str(api_key or "").strip()
    if not key:
        raise CPCBError("Enter your data.gov.in API key.")
    if not nationwide and not str(city).strip():
        raise CPCBError("Enter a city or enable the all-India search.")
    if not (1 <= page_size <= 1000):
        raise ValueError("page_size must be 1..1000")
    if not (1 <= max_pages <= 30):
        raise ValueError("max_pages must be 1..30")

    get = request_get or requests.get
    records = []
    offset = 0
    complete = False
    total = None
    seen_first_page = None
    pages = 0

    for _ in range(max_pages):
        params = {
            "api-key": key, "format": "json",
            "limit": page_size, "offset": offset
        }
        if not nationwide and city.strip():
            params["filters[city]"] = city.strip()
        if not nationwide and state.strip():
            params["filters[state]"] = state.strip().replace(" ", "_")

        try:
            response = get(API_URL, params=params, timeout=(10, 30))
        except requests.exceptions.SSLError as exc:
            raise CPCBError(
                "Secure HTTPS connection failed (SSL certificate error). "
                "Check your computer date/time and network, and update requests/certifi. "
                "Do not turn off SSL verification."
            ) from exc
        except requests.exceptions.ProxyError as exc:
            raise CPCBError(
                "The configured network proxy blocked the data.gov.in API. "
                "Try a permitted different network or contact your network administrator."
            ) from exc
        except requests.exceptions.ConnectTimeout as exc:
            raise CPCBError(
                "Connection timed out before reaching api.data.gov.in. "
                "Check internet access, DNS, firewall and whether the service is reachable."
            ) from exc
        except requests.exceptions.ReadTimeout as exc:
            raise CPCBError(
                "The data.gov.in server did not respond within 30 seconds. "
                "Try again later; the upstream service may be slow."
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            msg = str(exc).lower()
            if any(x in msg for x in (
                "getaddrinfo", "name or service not known", "name resolution",
                "nodename nor servname", "failed to resolve", "dns"
            )):
                detail = (
                    "DNS could not resolve api.data.gov.in. Check your internet "
                    "and try a trusted network."
                )
            elif "connection refused" in msg:
                detail = (
                    "api.data.gov.in refused the connection. The service may be "
                    "temporarily unavailable or blocked by a firewall."
                )
            else:
                detail = (
                    "The HTTPS connection to api.data.gov.in failed. "
                    "Check your network/firewall and the official site's availability."
                )
            raise CPCBError(detail) from exc
        except requests.RequestException as exc:
            raise CPCBError(
                "The API request failed (" + type(exc).__name__ + "). "
                "Check the connection and try again."
            ) from exc

        if response.status_code != 200:
            raise CPCBError(
                f"data.gov.in returned HTTP {response.status_code}. "
                "Check the API key, filters, and service availability."
            )
        try:
            payload = response.json()
        except ValueError as exc:
            raise CPCBError("The API returned invalid JSON, not pollutant data.") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
            raise CPCBError("The API response does not contain the expected 'records' list.")
        if str(payload.get("status", "ok")).lower() in {"error", "failed", "fail"}:
            raise CPCBError("The CPCB data API reported a request error; check your key and filters.")

        batch = payload["records"]
        pages += 1
        if not batch:
            complete = True
            break

        # Protect against an API ignoring offset (same first page repeatedly).
        signature = (str(batch[0]), len(batch))
        if pages == 1:
            seen_first_page = signature
        elif signature == seen_first_page:
            break

        records.extend(batch)
        offset += len(batch)
        try:
            total = int(payload.get("total"))
        except (TypeError, ValueError):
            pass

        if total is not None and offset >= total:
            complete = True
            break
        if total is None and len(batch) < page_size:
            complete = True
            break

    return normalize(records), complete, pages


def save_snapshot(dataframe, csv_path):
    """Archive only source records observed during an explicit user refresh.

    Records have both source timestamp and fetched timestamp, and unchanged
    source updates are deduplicated to prevent inventing extra hours.
    """
    if dataframe.empty:
        return 0
    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = dataframe.copy()
    data["fetched_at_ist"] = ist_now_naive()

    if path.exists():
        old = pd.read_csv(path, low_memory=False)
        for c in data.columns:
            if c not in old.columns:
                old[c] = np.nan
        combined = pd.concat([old, data], ignore_index=True)
    else:
        combined = data

    for c in ["last_update", "fetched_at_ist"]:
        combined[c] = pd.to_datetime(combined[c], errors="coerce")

    combined = combined.sort_values("fetched_at_ist").drop_duplicates(
        HISTORY_KEYS, keep="last"
    )
    tmp = path.with_suffix(".tmp")
    combined.to_csv(tmp, index=False)
    os.replace(tmp, path)
    return len(combined)


def load_station_history(csv_path, state, city, station, hours=6):
    path = Path(csv_path)
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_csv(path)
    if df.empty:
        return df
    df["last_update"] = pd.to_datetime(df["last_update"], errors="coerce")
    mask = (
        df["state"].eq(state) & df["city"].eq(city)
        & df["station"].eq(station)
        & df["last_update"].ge(pd.Timestamp(ist_now_naive()) - pd.Timedelta(hours=hours))
    )
    return df.loc[mask].sort_values("last_update")


def haversine_distances(latitude, longitude, coordinate_table):
    lat1 = np.radians(float(latitude))
    lon1 = np.radians(float(longitude))
    lat2 = np.radians(pd.to_numeric(coordinate_table["latitude"], errors="coerce"))
    lon2 = np.radians(pd.to_numeric(coordinate_table["longitude"], errors="coerce"))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
