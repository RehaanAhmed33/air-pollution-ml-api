"""Unified MySQL overview with interactive geographic station explorer.

Government rows are archived observations of unspecified source units/periods;
this page never calls them verified live station data.
"""
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from mysql_store import connect, initialize
from overview_service import overview_stats, station_directory, filter_directory, map_points, station_readings

st.title('🌏 Global Overview & Station Map')
st.caption('Government-published monitoring snapshot • MySQL archive • station map and searchable directory')
st.info('**Source: CPCB / Open Government Data India (archived CSV).** Values and timestamps are taken from the source file. Units, averaging periods and independent live-sensor freshness are not verified.')

@st.cache_data(ttl=120, show_spinner=False)
def load_overview():
    con = connect()
    try:
        initialize(con)
        return overview_stats(con), station_directory(con)
    finally:
        con.close()

@st.cache_data(ttl=120, show_spinner=False)
def load_station_details(station_id):
    con = connect()
    try:
        return station_readings(con, int(station_id))
    finally:
        con.close()

if st.button('↻ Refresh MySQL snapshot statistics'):
    load_overview.clear()
    load_station_details.clear()

try:
    stats, all_stations = load_overview()
except Exception:
    st.error('MySQL is unavailable. Check that the server is running and MYSQL_USER / MYSQL_PASSWORD are set in the same Command Prompt used to start Streamlit.')
    st.code('python check_mysql.py')
    st.stop()

st.subheader('Database overview')
a,b,c,d = st.columns(4)
a.metric('Archived stations', f"{stats['stations']:,}")
b.metric('Archived pollutant rows', f"{stats['readings']:,}")
c.metric('States represented', f"{stats['states']:,}")
d.metric('City/state groups', f"{stats['cities']:,}")

st.caption(f"Stored snapshots: {stats['snapshots']:,} · Stations with usable coordinates: {stats['geo_stations']:,} · Research notes: {stats['research_notes']:,}")
st.subheader('Source timestamps and freshness')
last_import=stats.get('last_import')
left,right=st.columns(2)
left.metric('Latest archived source timestamp', str(stats.get('latest_source_time') or 'Not recorded'))
right.metric('Last CSV imported into MySQL (UTC)', str(last_import.get('imported_at', 'Unknown') if last_import else 'No imports'))
if last_import:
    st.caption(f"Latest imported file: {last_import.get('filename','Unknown')} · CSV row count: {last_import.get('row_count',0):,}")
st.caption('Source timestamps are published by the provider; their timezone was not independently verified. The import time records when the local archive was created, **not** when a sensor last measured air pollution. This database is not a live feed.')

st.divider()
st.subheader('Search monitoring stations')
if all_stations.empty:
    st.warning('No stations are stored yet. Import the government CSV on the MySQL Monitoring page.')
    st.stop()

states = ['All states'] + sorted(all_stations['state'].dropna().astype(str).unique().tolist())
col_state,col_city=st.columns(2)
state=col_state.selectbox('State',states,index=states.index('Telangana') if 'Telangana' in states else 0)
subset=all_stations if state=='All states' else all_stations.loc[all_stations['state'].eq(state)]
cities=['All cities'] + sorted(subset['city'].dropna().astype(str).unique().tolist())
city=col_city.selectbox('City',cities,index=cities.index('Hyderabad') if state=='Telangana' and 'Hyderabad' in cities else 0)
term=st.text_input('Station or locality search',placeholder='Begumpet, Hyderabad, Delhi...')
only_mappable=st.checkbox('Only stations with coordinates',value=True)
selected=filter_directory(all_stations,state=state,city=city,search=term,only_mappable=only_mappable)

m1,m2=st.columns(2)
m1.metric('Matching stations',len(selected))
m2.metric('Mapped stations',len(map_points(selected)))

st.subheader('Interactive station map')
geo=map_points(selected)
if geo.empty:
    st.warning('No matching stations have valid saved coordinates. Change the filters or disable the coordinate filter to view the directory.')
else:
    import pydeck as pdk
    points=geo[['station','city','state','latitude','longitude','archived_readings']].copy()
    points['archived_readings']=pd.to_numeric(points['archived_readings'],errors='coerce').fillna(0).astype(int)
    city_zoom = city != 'All cities'
    state_zoom = state != 'All states'
    center_lat=float(points['latitude'].median())
    center_lon=float(points['longitude'].median())
    layer=pdk.Layer('ScatterplotLayer',data=points,get_position='[longitude, latitude]',
                    get_radius=4500 if not city_zoom else 950,
                    get_fill_color=[31,119,180,175],get_line_color=[12,64,97,230],
                    get_line_width=120,stroked=True,pickable=True,auto_highlight=True)
    chart=pdk.Deck(
        map_style='https://basemaps.cartocdn.com/gl/positron-gl-style/style.json',
        layers=[layer],
        initial_view_state=pdk.ViewState(latitude=center_lat,longitude=center_lon,
            zoom=9.5 if city_zoom else 6.5 if state_zoom else 4.2,pitch=0),
        tooltip={'html':'<b>{station}</b><br/>{city}, {state}<br/>Archived pollutant rows: {archived_readings}',
                 'style':{'backgroundColor':'#152538','color':'white'}},
    )
    st.pydeck_chart(chart, use_container_width=True)
    st.caption('Map pins represent coordinates from the imported government CSV. They do not indicate live reporting status; map tiles need internet access.')

st.subheader('Station directory')
show=['station','city','state','latitude','longitude','pollutant_types','archived_readings','latest_source_time']
st.dataframe(selected[show],hide_index=True,use_container_width=True)
if not selected.empty:
    st.download_button('Download filtered station directory (CSV)',
        selected[show].to_csv(index=False).encode('utf-8'),
        file_name='archived_station_directory.csv',mime='text/csv')
    choices={int(x['id']):f"{x['station']} — {x['city']}, {x['state']}" for _,x in selected.iterrows()}
    chosen=st.selectbox('Inspect archived pollutant data for a station',
        list(choices),format_func=lambda sid:choices[sid])
    try:
        details=load_station_details(chosen)
        if details.empty:
            st.info('This station has no archived readings.')
        else:
            st.dataframe(details,hide_index=True,use_container_width=True)
            st.caption('Raw values are displayed exactly as stored. A missing Reported_unit or Averaging_period field means that the source metadata is not verified; do not use these raw values as hourly XGBoost feature inputs.')
    except Exception:
        st.warning('Could not load this station’s archived readings from MySQL.')

st.divider()
st.subheader('Data-source guide')
st.markdown('''
- **Archived CPCB/OGD CSV:** government-published records stored in MySQL; units/averaging periods not verified.
- **Open-Meteo/CAMS:** externally **modelled** pollution concentrations shown on the prediction dashboard.
- **XGBoost:** **our trained ML model**, which produces an experimental next-hour PM2.5 prediction from modelled and sometimes estimated inputs.
- **Historical research:** original training/test dataset and evaluated test predictions; distinct from the current modelled environment.
''')
st.page_link('simple_location_dashboard.py',label='Go to next-hour XGBoost prediction',icon='🔮')
