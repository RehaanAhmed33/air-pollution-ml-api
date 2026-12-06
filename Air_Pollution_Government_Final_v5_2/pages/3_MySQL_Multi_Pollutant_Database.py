"""MySQL-backed government pollution snapshots; no SQLite required at runtime."""
import sys
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from mysql_store import connect, initialize, fetch_df, import_cpcb_csv, count_table

st.title('Multi-Pollutant Monitoring — MySQL')
st.caption('CPCB/OGD government snapshot archive • MySQL relational database')
st.info('Raw government values have unverified concentration units and averaging periods. They are not validated hourly sensor inputs for XGBoost.')

try:
    conn = connect()
    initialize(conn)
except Exception:
    st.error('Unable to connect to MySQL. Check the MySQL server, database, MYSQL_USER and MYSQL_PASSWORD. See README_MYSQL.md.')
    st.stop()

try:
    st.subheader('1. Import government CSV')
    upload = st.file_uploader('Upload official CPCB/OGD India CSV', type=['csv'])
    if upload is not None and st.button('Import into MySQL', type='primary'):
        try:
            added, n, message = import_cpcb_csv(upload.getvalue(), upload.name, connection=conn)
            if added:
                st.success(f'Imported {n:,} pollutant records. {message}')
            else:
                st.info(message)
        except ValueError as exc:
            st.error(str(exc))
        except Exception:
            st.error('Import failed; check that MySQL is running and the CSV format is valid. No partial import should be retained.')

    snap = fetch_df(conn, 'SELECT id, filename, imported_at, row_count FROM snapshots ORDER BY id DESC')
    a,b,c = st.columns(3)
    a.metric('Stored snapshots', count_table(conn,'snapshots'))
    b.metric('Saved stations', count_table(conn,'stations'))
    c.metric('Pollutant records', count_table(conn,'readings'))
    if snap.empty:
        st.info('Import the official CSV or run the SQLite-to-MySQL migration script to populate this database.')
        st.stop()

    snapshot_id = st.selectbox('2. Snapshot', snap.id.astype(int).tolist(),
        format_func=lambda x: f'#{x} — {snap.loc[snap.id==x,"filename"].iloc[0]}')
    stations = fetch_df(conn, '''SELECT s.id, s.name AS station, s.city, s.state,
        s.latitude, s.longitude, COUNT(r.id) AS pollutant_fields,
        SUM(CASE WHEN r.avg_numeric IS NOT NULL THEN 1 ELSE 0 END) AS numeric_averages
        FROM readings r JOIN stations s ON r.station_id=s.id
        WHERE r.snapshot_id=%s
        GROUP BY s.id,s.name,s.city,s.state,s.latitude,s.longitude
        ORDER BY s.state,s.city,s.name''', (int(snapshot_id),))
    if stations.empty:
        st.warning('No station records in this snapshot.')
        st.stop()

    states = sorted(stations['state'].unique().tolist())
    state = st.selectbox('State', states, index=states.index('Telangana') if 'Telangana' in states else 0)
    cities = sorted(stations.loc[stations.state==state,'city'].unique().tolist())
    city = st.selectbox('City', cities, index=cities.index('Hyderabad') if 'Hyderabad' in cities else 0)
    selected = stations[(stations.state==state)&(stations.city==city)].copy()
    x,y,z = st.columns(3)
    x.metric('Stations',len(selected))
    y.metric('Pollutant fields',int(selected['pollutant_fields'].sum()))
    z.metric('Numeric averages',int(selected['numeric_averages'].sum()))
    st.subheader('3. Monitoring stations')
    st.dataframe(selected[['station','latitude','longitude','pollutant_fields','numeric_averages']],hide_index=True,width='stretch')

    names = dict(zip(selected.id.astype(int),selected.station))
    chosen_id = st.selectbox('Inspect station',list(names),format_func=lambda sid:names[sid])
    readings = fetch_df(conn, '''SELECT pollutant AS Pollutant,raw_min AS Minimum,
        raw_max AS Maximum,raw_avg AS Average,source_time AS Source_timestamp,
        CASE WHEN avg_numeric IS NULL THEN 'Missing / non-numeric'
             ELSE 'Numeric raw value' END AS Status
        FROM readings WHERE snapshot_id=%s AND station_id=%s ORDER BY pollutant''',
        (int(snapshot_id),int(chosen_id)))
    st.subheader('4. Pollutant readings')
    st.dataframe(readings,hide_index=True,width='stretch')

    pollutants = fetch_df(conn, 'SELECT DISTINCT pollutant FROM readings WHERE snapshot_id=%s ORDER BY pollutant',(int(snapshot_id),))
    chosen_pol = st.selectbox('5. Compare pollutant', pollutants.pollutant.tolist())
    comparison = fetch_df(conn, '''SELECT s.name AS Station, r.avg_numeric AS Raw_average
        FROM readings r JOIN stations s ON r.station_id=s.id
        WHERE r.snapshot_id=%s AND s.state=%s AND s.city=%s AND r.pollutant=%s
          AND r.avg_numeric IS NOT NULL ORDER BY r.avg_numeric DESC''',
        (int(snapshot_id),state,city,chosen_pol))
    if not comparison.empty:
        st.bar_chart(comparison.set_index('Station')['Raw_average'])
        st.caption('Comparison of RAW government values, not verified concentration values.')
    else:
        st.write('No numeric values for this pollutant.')

    st.subheader('6. Archived source timestamps')
    history = fetch_df(conn, '''SELECT r.source_time,r.avg_numeric,sp.imported_at
        FROM readings r JOIN snapshots sp ON sp.id=r.snapshot_id
        WHERE r.station_id=%s AND r.pollutant=%s AND r.avg_numeric IS NOT NULL
        ORDER BY r.source_time DESC,sp.imported_at DESC''',(int(chosen_id),chosen_pol))
    if not history.empty:
        history = history.drop_duplicates('source_time')
    st.metric('Distinct source timestamps',len(history))
    if not history.empty:
        st.dataframe(history,hide_index=True,width='stretch')
    st.caption('A snapshot archive does not establish verified continuous hourly sensor history.')
finally:
    conn.close()
