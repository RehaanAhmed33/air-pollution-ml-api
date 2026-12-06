"""MySQL 8+ data access for archived CPCB snapshots and user research notes.

This module is the application's ONLY monitoring-database backend. Database
credentials come from the operating system; no credentials are bundled.
Government values retain their raw units/averaging limitations and are never
silently turned into verified sensor measurements.
"""
from __future__ import annotations

import hashlib
import io
import math
import os
from datetime import datetime, timezone

import pandas as pd

REQUIRED_CSV_COLUMNS = (
    'country', 'state', 'city', 'station', 'last_update',
    'latitude', 'longitude', 'pollutant_id',
    'pollutant_min', 'pollutant_max', 'pollutant_avg',
)

DDL = (
    '''CREATE TABLE IF NOT EXISTS snapshots (
        id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
        file_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
        filename VARCHAR(255) NOT NULL,
        imported_at VARCHAR(40) NOT NULL,
        row_count INT NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''',
    '''CREATE TABLE IF NOT EXISTS stations (
        id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
        country VARCHAR(64) NOT NULL,
        state VARCHAR(120) NOT NULL,
        city VARCHAR(120) NOT NULL,
        name VARCHAR(255) NOT NULL,
        latitude DOUBLE NULL,
        longitude DOUBLE NULL,
        UNIQUE KEY uq_station_identity (country, state, city, name)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''',
    '''CREATE TABLE IF NOT EXISTS readings (
        id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
        snapshot_id BIGINT NOT NULL,
        station_id BIGINT NOT NULL,
        source_time DATETIME NOT NULL,
        pollutant VARCHAR(32) NOT NULL,
        raw_min VARCHAR(64),
        raw_max VARCHAR(64),
        raw_avg VARCHAR(64),
        avg_numeric DOUBLE NULL,
        reported_unit VARCHAR(64) NULL,
        averaging_period VARCHAR(64) NULL,
        UNIQUE KEY uq_reading (snapshot_id, station_id, source_time, pollutant),
        KEY ix_readings_station_time (station_id, source_time),
        CONSTRAINT fk_reading_snapshot FOREIGN KEY (snapshot_id) REFERENCES snapshots(id) ON DELETE RESTRICT,
        CONSTRAINT fk_reading_station FOREIGN KEY (station_id) REFERENCES stations(id) ON DELETE RESTRICT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''',
    '''CREATE TABLE IF NOT EXISTS research_notes (
        id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
        station_id BIGINT NOT NULL,
        category VARCHAR(32) NOT NULL,
        note TEXT NOT NULL,
        created_at_utc VARCHAR(40) NOT NULL,
        updated_at_utc VARCHAR(40) NOT NULL,
        KEY idx_notes_station (station_id),
        CONSTRAINT fk_note_station FOREIGN KEY (station_id) REFERENCES stations(id) ON DELETE RESTRICT,
        CONSTRAINT ck_note_length CHECK (CHAR_LENGTH(TRIM(note)) BETWEEN 1 AND 2000)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''',
)


def mysql_settings():
    """Require an explicit database user and password from the environment."""
    port = int(os.environ.get('MYSQL_PORT', '3306'))
    if not 1 <= port <= 65535:
        raise ValueError('MYSQL_PORT is outside the valid range')
    user = os.environ.get('MYSQL_USER', '').strip()
    password = os.environ.get('MYSQL_PASSWORD', '')
    db_name = os.environ.get('MYSQL_DATABASE', 'air_pollution_monitoring').strip()
    if not user or not password:
        raise RuntimeError('Set MYSQL_USER and MYSQL_PASSWORD in Anaconda Prompt before starting Streamlit.')
    if not db_name or not all(c.isalnum() or c == '_' for c in db_name):
        raise ValueError('MYSQL_DATABASE must contain letters, numbers or underscores only.')
    return dict(host=os.environ.get('MYSQL_HOST', '127.0.0.1'), port=port,
                user=user, password=password, database=db_name,
                connection_timeout=8, autocommit=False)


def connect():
    try:
        import mysql.connector
    except ImportError as exc:
        raise RuntimeError('MySQL driver missing: python -m pip install mysql-connector-python') from exc
    return mysql.connector.connect(**mysql_settings())


def initialize(con):
    cur = con.cursor()
    try:
        for ddl in DDL:
            cur.execute(ddl)
        con.commit()
    finally:
        cur.close()


def fetch_all(con, sql: str, params=()):
    """Parameterized SQL select -> list of dictionaries, no SQLAlchemy dependency."""
    cur = con.cursor(dictionary=True)
    try:
        cur.execute(sql, tuple(params))
        return cur.fetchall()
    finally:
        cur.close()


def fetch_df(con, sql: str, params=()):
    return pd.DataFrame(fetch_all(con, sql, params))


def count_table(con, table):
    # Table identifier must not come from user input.
    if table not in ('snapshots', 'stations', 'readings', 'research_notes'):
        raise ValueError('Unsupported table')
    return int(fetch_all(con, f'SELECT COUNT(*) AS n FROM {table}')[0]['n'])


def numeric_or_none(x):
    if x is None or str(x).strip().lower() in {'', 'na', 'nan', '-', '--', 'none', 'null'}:
        return None
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def parse_csv(contents):
    if len(contents) > 25 * 1024 * 1024:
        raise ValueError('The CSV exceeds the 25 MB import limit.')
    frame = pd.read_csv(io.BytesIO(contents), dtype=str, keep_default_na=False)
    frame.columns = [s.strip() for s in frame.columns]
    missing = [s for s in REQUIRED_CSV_COLUMNS if s not in frame.columns]
    if missing:
        raise ValueError('Missing columns in CSV: '+', '.join(missing))
    return frame


def import_cpcb_csv(contents: bytes, filename: str, *, connection=None):
    """Import a CSV as one atomic snapshot. Identical uploads are idempotent."""
    df = parse_csv(contents)
    digest = hashlib.sha256(contents).hexdigest()
    own = connection is None
    con = connection or connect()
    try:
        initialize(con)
        prior = fetch_all(con, 'SELECT id FROM snapshots WHERE file_hash=%s', (digest,))
        if prior:
            return False, 0, 'This exact CSV has already been imported.'

        rows = []
        station_infos = {}
        skipped = 0
        for _, row in df.iterrows():
            country, state, city, name = [str(row[s]).strip() for s in ('country', 'state', 'city', 'station')]
            pollutant = str(row['pollutant_id']).strip().upper().replace('OZONE', 'O3')
            stamp = pd.to_datetime(str(row['last_update']).strip(), format='%d-%m-%Y %H:%M:%S', errors='coerce')
            if any(not v for v in (country, state, city, name, pollutant)) or pd.isna(stamp):
                skipped += 1
                continue
            identity = (country, state, city, name)
            lat, lon = numeric_or_none(row['latitude']), numeric_or_none(row['longitude'])
            if lat is None or lon is None or not (-90<=lat<=90 and -180<=lon<=180):
                lat, lon = None, None
            # Retain any valid original coordinate; no inferred coordinates.
            if identity not in station_infos or (station_infos[identity][0] is None and lat is not None):
                station_infos[identity] = (lat, lon)
            raw = tuple(str(row[s]).strip() for s in ('pollutant_min','pollutant_max','pollutant_avg'))
            rows.append((identity, stamp.to_pydatetime(), pollutant, *raw, numeric_or_none(raw[2])))

        cur = con.cursor()
        try:
            cur.execute('INSERT INTO snapshots (file_hash,filename,imported_at,row_count) VALUES (%s,%s,%s,%s)',
                        (digest, filename[:255], datetime.now(timezone.utc).isoformat(), len(df)))
            snapshot_id = cur.lastrowid
            ids = {}
            for identity, (lat, lon) in station_infos.items():
                cur.execute('''INSERT INTO stations(country,state,city,name,latitude,longitude)
                    VALUES(%s,%s,%s,%s,%s,%s)
                    ON DUPLICATE KEY UPDATE
                        latitude=COALESCE(stations.latitude, VALUES(latitude)),
                        longitude=COALESCE(stations.longitude, VALUES(longitude))''', (*identity, lat, lon))
                cur.execute('SELECT id FROM stations WHERE country=%s AND state=%s AND city=%s AND name=%s', identity)
                ids[identity] = int(cur.fetchone()[0])
            insert_sql = '''INSERT IGNORE INTO readings
                (snapshot_id,station_id,source_time,pollutant,raw_min,raw_max,raw_avg,avg_numeric)
                VALUES(%s,%s,%s,%s,%s,%s,%s,%s)'''
            values = [(snapshot_id, ids[identity], stamp, pollutant, raw_min, raw_max, raw_avg, avg)
                      for identity, stamp, pollutant, raw_min, raw_max, raw_avg, avg in rows]
            for value in values:
                cur.execute(insert_sql, value)
            saved = len(values)  # unique in the source export; verify committed rows below
            con.commit()
            actual = fetch_all(con, 'SELECT COUNT(*) AS n FROM readings WHERE snapshot_id=%s', (snapshot_id,))[0]['n']
            return True, int(actual), f'{skipped} invalid rows skipped; {len(values)-actual} duplicate rows omitted.'
        except Exception:
            con.rollback()
            raise
        finally:
            cur.close()
    finally:
        if own:
            con.close()
