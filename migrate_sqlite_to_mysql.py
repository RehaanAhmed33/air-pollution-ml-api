"""ONE-TIME transfer from a read-only legacy SQLite backup to MySQL.

No SQLite connection is used by the running dashboard. This migration helper
reads the old file once, preserves IDs and checks all row counts before commit.
Re-run against an empty MySQL project database for a fresh migration.
"""
import argparse
import sqlite3
from pathlib import Path
from mysql_store import connect, initialize, count_table

TABLES = ('snapshots','stations','readings','research_notes')
COLUMNS = {
    'snapshots': ('id','file_hash','filename','imported_at','row_count'),
    'stations': ('id','country','state','city','name','latitude','longitude'),
    'readings': ('id','snapshot_id','station_id','source_time','pollutant','raw_min','raw_max','raw_avg','avg_numeric','reported_unit','averaging_period'),
    'research_notes': ('id','station_id','category','note','created_at_utc','updated_at_utc'),
}


def migrate(source: Path, con):
    if not source.is_file():
        raise FileNotFoundError(f'Legacy database not found: {source}')
    initialize(con)
    existing = {t:count_table(con,t) for t in TABLES}
    if any(existing.values()):
        raise RuntimeError(f'MySQL database already contains records {existing}. Migration stops to avoid duplicate or overwritten data.')
    # Open read-only; migration never modifies the SQLite backup.
    old = sqlite3.connect(f'{source.resolve().as_uri()}?mode=ro', uri=True)
    old.row_factory=sqlite3.Row
    try:
        schema={row[0] for row in old.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        expected={t:old.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] if t in schema else 0 for t in TABLES}
        if not {'snapshots','stations','readings'}.issubset(schema):
            raise ValueError('SQLite source is missing its core monitoring tables.')
        cur=con.cursor()
        try:
            for table in TABLES:
                if table not in schema:
                    continue
                cols=COLUMNS[table]
                placeholder=','.join(['%s']*len(cols))
                names=','.join(cols)  # known constant identifiers only
                sql=f'INSERT INTO {table} ({names}) VALUES ({placeholder})'
                rows=old.execute(f'SELECT {names} FROM {table} ORDER BY id')
                while True:
                    batch=rows.fetchmany(500)
                    if not batch:
                        break
                    cur.executemany(sql,[tuple(row[col] for col in cols) for row in batch])
            actual={t:count_table(con,t) for t in TABLES}
            if actual != expected:
                raise RuntimeError(f'Count mismatch! SQLite={expected}, MySQL={actual}')
            con.commit()
            return expected
        except Exception:
            con.rollback()
            raise
        finally:
            cur.close()
    finally:
        old.close()


def main():
    parser=argparse.ArgumentParser(description='Safely migrate the original monitoring SQLite file into an empty MySQL database.')
    parser.add_argument('--source',default='migration/legacy_sqlite_backup.db')
    args=parser.parse_args()
    con=connect()
    try:
        counts=migrate(Path(args.source),con)
        print('MySQL migration completed:',counts)
    finally:
        con.close()

if __name__=='__main__':
    main()
