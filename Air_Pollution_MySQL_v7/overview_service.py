"""Read-only MySQL overview, station directory and data provenance helpers.

The government feed is a snapshot archive. Its time metadata and raw values are
not interpreted as verified hourly PM2.5 measurements. No new tables or migration
are needed. All user-facing SQL selection filters are in-memory/parameterized.
"""
from __future__ import annotations

import math

import pandas as pd

from mysql_store import fetch_all, fetch_df, count_table


def overview_stats(con) -> dict:
    """Return only stored/archive statistics, never invented live station counts."""
    result = {table: count_table(con, table) for table in
              ('snapshots', 'stations', 'readings', 'research_notes')}
    counts = fetch_all(con, '''SELECT COUNT(DISTINCT state) AS states,
        COUNT(DISTINCT state, city) AS cities,
        SUM(CASE WHEN latitude BETWEEN -90 AND 90 AND
            longitude BETWEEN -180 AND 180 THEN 1 ELSE 0 END) AS geo_stations
        FROM stations''')[0]
    result.update({name: int(counts[name] or 0) for name in
                   ('states', 'cities', 'geo_stations')})
    time = fetch_all(con, 'SELECT MIN(source_time) AS oldest_source_time, MAX(source_time) AS latest_source_time FROM readings')[0]
    result.update(time)
    latest = fetch_all(con, '''SELECT filename, imported_at, row_count
        FROM snapshots ORDER BY id DESC LIMIT 1''')
    result['last_import'] = latest[0] if latest else None
    return result


def station_directory(con) -> pd.DataFrame:
    """One row per station, with reading counts and latest archived time."""
    return fetch_df(con, '''SELECT s.id, s.name AS station, s.city, s.state,
        s.country, s.latitude, s.longitude,
        COUNT(r.id) AS archived_readings,
        COUNT(DISTINCT r.pollutant) AS pollutant_types,
        MAX(r.source_time) AS latest_source_time
        FROM stations s LEFT JOIN readings r ON r.station_id=s.id
        GROUP BY s.id, s.name, s.city, s.state, s.country,
                 s.latitude, s.longitude
        ORDER BY s.state, s.city, s.name''')


def filter_directory(df: pd.DataFrame, *, state='All states', city='All cities',
                     search='', only_mappable=False) -> pd.DataFrame:
    """Case-insensitive literal search; no regex or user-controlled SQL."""
    if df.empty:
        return df.copy()
    result = df.copy()
    if state != 'All states':
        result = result.loc[result['state'].eq(state)]
    if city != 'All cities':
        result = result.loc[result['city'].eq(city)]
    if search.strip():
        term = search.strip()
        matched = (result['station'].fillna('').astype(str).str.contains(term, case=False, regex=False)
                   | result['city'].fillna('').astype(str).str.contains(term, case=False, regex=False)
                   | result['state'].fillna('').astype(str).str.contains(term, case=False, regex=False))
        result = result.loc[matched]
    if only_mappable:
        result = map_points(result)
    return result.reset_index(drop=True)


def map_points(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only real stored, valid geographic coordinates for maps."""
    if df.empty:
        return df.copy()
    result = df.copy()
    result['latitude'] = pd.to_numeric(result['latitude'], errors='coerce')
    result['longitude'] = pd.to_numeric(result['longitude'], errors='coerce')
    valid = (result['latitude'].between(-90,90) & result['longitude'].between(-180,180)
             & result['latitude'].notna() & result['longitude'].notna())
    return result.loc[valid].copy()


def station_readings(con, station_id: int) -> pd.DataFrame:
    """Read-only government station data. Never substitute raw values into ML."""
    station_id = int(station_id)
    if station_id < 1:
        raise ValueError('Invalid station identifier.')
    return fetch_df(con, '''SELECT r.pollutant AS Pollutant, r.raw_avg AS Raw_average,
        r.raw_min AS Raw_minimum, r.raw_max AS Raw_maximum,
        r.reported_unit AS Reported_unit, r.averaging_period AS Averaging_period,
        r.source_time AS Source_timestamp,
        sp.filename AS Dataset_filename, sp.imported_at AS Imported_at_UTC
        FROM readings r JOIN snapshots sp ON sp.id=r.snapshot_id
        WHERE r.station_id=%s
        ORDER BY r.source_time DESC, r.pollutant ASC''', (station_id,))
