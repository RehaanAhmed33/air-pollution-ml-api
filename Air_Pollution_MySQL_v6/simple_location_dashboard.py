"""Location-based dashboard: real saved XGBoost historical forecasts + monitoring.

Launch: python -m streamlit run simple_location_dashboard.py
This explicitly separates *our* historical XGBoost from modelled current Open-Meteo data.
"""
from __future__ import annotations
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st
from historical_xgboost_service import (
    find_prediction_files, load_saved_xgboost, closest_historical_site,
    historical_window,
)
from pm25_alerts import assess_next_hour_pm25
from live_xgboost_service import (
    fetch_modelled_inputs, prepare_experimental_features, predict_xgboost,
    InputUnavailable,
)
from simple_location_service import (
    geocode_india, get_air_quality, unusual_hourly_changes,
    nearest_archived_station, POLLUTANTS,
)

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title='Air Pollution — Experimental XGBoost & Monitoring',page_icon='🌍',layout='wide')
st.title('🌍 Air Pollution — Our XGBoost & Pollution Monitoring')
st.caption('Select a location → our experimental XGBoost prediction → pollutant values → PM2.5 change graph')
st.page_link('pages/1_Global_Overview_and_Station_Map.py', label='🌏 Open global overview, interactive station map and directory')

@st.cache_data(ttl=120, show_spinner=False)
def archive_headline():
    # Keep the forecast operational when the optional MySQL archive is offline.
    from mysql_store import connect
    from overview_service import overview_stats
    con = connect()
    try:
        return overview_stats(con)
    finally:
        con.close()

try:
    archive = archive_headline()
    row = st.columns(3)
    row[0].metric('Archived government stations', f"{archive['stations']:,}")
    row[1].metric('MySQL pollutant records', f"{archive['readings']:,}")
    row[2].metric('Imported snapshots', f"{archive['snapshots']:,}")
    st.caption('**Archived CPCB/OGD snapshot**, not live station counts. See Overview for exact source and import timestamps.')
except Exception:
    st.caption('MySQL snapshot overview unavailable. Location-based prediction can still run if its environmental API is available.')

@st.cache_data(ttl=3600, show_spinner=False)
def locate_city(name):
    return geocode_india(name)

@st.cache_data(ttl=900, show_spinner=False)
def load_air(lat, lon):
    return get_air_quality(lat, lon)

@st.cache_data(show_spinner=False)
def load_predictions(filename, companion, modified_at):
    return load_saved_xgboost(filename, companion)

with st.form('location_search'):
    kind=st.radio('Search by', ['City or area','Latitude and longitude'],horizontal=True)
    if kind=='City or area':
        city=st.text_input('Enter location',value='Delhi',placeholder='Delhi, Hyderabad, Mumbai...')
    else:
        aa,bb=st.columns(2)
        latitude=aa.number_input('Latitude',min_value=-90.0,max_value=90.0,value=28.6139,format='%.5f')
        longitude=bb.number_input('Longitude',min_value=-180.0,max_value=180.0,value=77.2090,format='%.5f')
    search=st.form_submit_button('Show pollution results',type='primary')

if search:
    st.session_state.pop('selected_location',None)
    st.session_state.pop('places',None)
    try:
        if kind=='City or area':
            matches=locate_city(city)
            if matches: st.session_state['places']=matches
            else: st.error('Location not found. Try another city or enter coordinates.')
        else:
            st.session_state['selected_location']={'label':f'{latitude:.5f}, {longitude:.5f}', 'latitude':latitude,'longitude':longitude}
    except (ValueError,RuntimeError) as e:
        st.error(str(e))

places=st.session_state.get('places')
if places:
    if len(places)>1:
        index=st.selectbox('Choose the matching place',list(range(len(places))),format_func=lambda i:places[i]['label'])
        if st.button('Use this location'):
            st.session_state['selected_location']=places[index]
    else:
        st.session_state['selected_location']=places[0]

place=st.session_state.get('selected_location')
if place is None:
    st.info('Enter a location above to view XGBoost historical predictions and pollution data.')
    st.stop()

la,lo=float(place['latitude']),float(place['longitude'])
st.subheader('📍 '+place['label'])
st.caption(f'Coordinates: {la:.5f}, {lo:.5f}')


# --- SECTION 1: Fresh inference by OUR trained XGBoost, with clearly labelled modelled inputs ---
@st.cache_data(ttl=900, show_spinner=False)
def build_current_xgb_inputs(lat, lon):
    air, weather = fetch_modelled_inputs(lat, lon)
    return prepare_experimental_features(lat, lon, air, weather)

@st.cache_data(ttl=900, show_spinner=False)
def infer_current_xgb(prepared):
    return predict_xgboost(prepared)

st.header('1. Our XGBoost — next-hour PM2.5 prediction')
st.caption('Experimental prediction using modelled environmental data and historical estimates; not verified station measurements.')
try:
    with st.spinner('Fetching modelled hourly history and building our XGBoost features...'):
        fresh = build_current_xgb_inputs(round(la, 5), round(lo, 5))
    coverage = fresh['site_coverage']
    if coverage['outside_evaluated_coverage']:
        st.error(f"Location is {coverage['distance_km']:.0f} km from the nearest training site (over the 50 km evaluated-coverage threshold). This result would be out-of-coverage extrapolation.")
    else:
        st.caption(f"Nearest training coordinate: {coverage['distance_km']:.1f} km away.")
    with st.spinner('Running our saved XGBoost model (local Joblib or deployed FastAPI)...'):
        inference = infer_current_xgb(fresh['features'])
    cols = st.columns(3)
    cols[0].metric('OUR XGBoost next-hour PM2.5', f"{inference['predicted_pm25_ugm3']:.1f} µg/m³")
    cols[1].metric('Input PM2.5 (modelled)', f"{fresh['observation']['PM2_5_ugm3']:.1f} µg/m³")
    delta = inference['predicted_pm25_ugm3']-fresh['observation']['PM2_5_ugm3']
    cols[2].metric('Predicted change', f"{delta:+.1f} µg/m³")
    st.caption(f"Input hour: {fresh['anchor_time_ist']} IST → forecast hour: {fresh['target_time_ist']} IST · {inference['execution']}")
    # Relative pollution flag based ONLY on current/past modelled hourly PM2.5.
    # Never label this as an official AQI warning or a verified sensor anomaly.
    st.subheader('Next-hour PM2.5 alert — compared with recent usual levels')
    try:
        alert = assess_next_hour_pm25(
            inference['predicted_pm25_ugm3'],
            fresh['observation']['PM2_5_ugm3'],
            fresh['recent_modelled_pm25_ugm3'],
        )
        if alert['category'] == 'watch':
            st.warning('**' + alert['status'] + '** — ' + alert['detail'])
        elif alert['category'] == 'change':
            st.info('**' + alert['status'] + '** — ' + alert['detail'])
        else:
            st.success('**' + alert['status'] + '** — ' + alert['detail'])
        base_col, upper_col, rank_col = st.columns(3)
        base_col.metric('Recent typical PM2.5 (median)', f"{alert['median']:.1f} µg/m³")
        upper_col.metric('Higher-than-usual reference (90th percentile)', f"{alert['upper_90th']:.1f} µg/m³")
        rank_col.metric('Higher than recent modelled hours', f"{alert['higher_than_percent']:.0f}%")
        usual_delta = alert['predicted'] - alert['median']
        st.caption(f"Compared with the recent typical value: {usual_delta:+.1f} µg/m³; higher than {alert['higher_than_percent']:.0f}% of past modelled hours.")
        st.caption('Unusual = above recent modelled levels, not an official air-quality safety threshold.')
        if fresh['interpolated_pm25_history_hours']:
            st.caption(
                f"This recent reference includes {fresh['interpolated_pm25_history_hours']} "
                "interpolated modelled hours, so confidence is additionally limited."
            )
    except ValueError as alert_error:
        st.info('Not enough compatible recent modelled history for an unusualness comparison: ' + str(alert_error))
    with st.expander('Inspect the 32 inputs and their origins'):
        origins = fresh['provenance']
        rows = [{'Feature':k, 'Value':round(float(v),5), 'Origin': origins.get(k,'Computed from timestamp or modelled PM2.5 history')} for k,v in fresh['features'].items()]
        st.dataframe(pd.DataFrame(rows), width='stretch',hide_index=True)
        st.caption('Historical estimated fields: ' + (', '.join(fresh['estimated_fields']) if fresh['estimated_fields'] else 'none'))
except (InputUnavailable, ValueError, RuntimeError) as exc:
    st.error('Could not produce a new XGBoost prediction: ' + str(exc))
    st.caption('Historical XGBoost predictions and current modelled pollution visualizations remain available below.')


# --- SECTIONS 2–3: Pollutant estimates and change graph ---
st.header('2. Pollutant values for the selected location')
st.caption('Modelled concentrations from Open-Meteo/CAMS; not CPCB station measurements.')
try:
    with st.spinner('Fetching modelled hourly pollution data...'):
        result=load_air(round(la,5),round(lo,5))
except (ValueError,RuntimeError) as e:
    st.warning(f'Environmental provider unavailable: {e}')
    result=None

if result:
    st.caption(f"**Data source:** Open-Meteo/CAMS (modelled, not measured). Provider hour: {result['current_time']} IST. Last API retrieval: {result.get('retrieved_at_utc','Unknown')} UTC (cached for up to 15 minutes).")
    values=result['values']
    order=['PM2.5','PM10','CO','NO₂','SO₂','O₃','Dust']
    for start in (0,4):
        fields=order[start:start+4]
        cols=st.columns(len(fields))
        for col,name in zip(cols,fields):
            val=values.get(name)
            col.metric(name,'Unavailable' if val is None else f'{val:.1f} µg/m³')

    st.header('3. PM2.5 increase/decrease graph')
    changes, threshold=unusual_hourly_changes(result['past'])
    if changes.empty:
        st.warning('No consecutive past hourly PM2.5 changes to plot.')
    else:
        window=changes.tail(48)
        chart=alt.Chart(window).mark_bar().encode(
            x=alt.X('time:T',title='Time (IST)'),
            y=alt.Y('change:Q',title='Hourly PM2.5 increase/decrease (µg/m³)'),
            color=alt.Color('direction:N',scale=alt.Scale(domain=['Increase','Decrease','No change'],range=['#D94841','#1D9E75','#89919A'])),
            tooltip=[alt.Tooltip('time:T',title='Time'),alt.Tooltip('change:Q',format='+.1f'),'direction:N','unusual:N'])
        st.altair_chart(chart.properties(height=320),width='stretch')
        st.caption('Red = increase; green = decrease. Based on modelled hourly concentrations.')
        if threshold is not None:
            st.caption(f"{int(window['unusual'].sum())} larger changes exceeded an exploratory threshold of {threshold:.1f} µg/m³; this is not our historical anomaly classifier.")

    st.subheader('Hourly and daily pollutant trends — modelled history')
    raw_history = result.get('hourly_history')
    if raw_history is None or raw_history.empty:
        st.info('Modelled hourly pollutant history is not available for this location.')
    else:
        mode_col, pollutant_col = st.columns(2)
        granularity = mode_col.radio('Time aggregation', ('Hourly', 'Daily average'), horizontal=True)
        chosen_name = pollutant_col.selectbox('Pollutant trend', list(POLLUTANTS.values()))
        source_field = next(key for key, display in POLLUTANTS.items() if display == chosen_name)
        series = raw_history[['time', source_field]].dropna().rename(columns={source_field:'Concentration'}).copy()
        if series.empty:
            st.warning('No values with validated concentration units for this pollutant.')
        else:
            if granularity == 'Daily average':
                series['time'] = pd.to_datetime(series['time']).dt.floor('D')
                series = series.groupby('time', as_index=False)['Concentration'].mean()
            chart = alt.Chart(series).mark_line(point=True).encode(
                x=alt.X('time:T', title='Time (IST)' if granularity=='Hourly' else 'Day (IST)'),
                y=alt.Y('Concentration:Q', title=f'{chosen_name} (µg/m³)', scale=alt.Scale(zero=False)),
                tooltip=[alt.Tooltip('time:T',title='Time'),
                         alt.Tooltip('Concentration:Q',title=f'{chosen_name} (µg/m³)',format='.1f')]
            ).properties(height=290)
            st.altair_chart(chart, width='stretch')
            st.caption(f'{len(series)} {"hourly" if granularity=="Hourly" else "daily"} points from Open-Meteo/CAMS modelled estimates. Daily averages use available modelled hours, including partial days; they are NOT historical government sensor measurements.')

# --- SECTION 4: Saved historical evaluation, optional ---
with st.expander('4. Historical XGBoost predictions and accuracy (optional)', expanded=False):
    st.subheader('Saved XGBoost historical test')
    st.caption('Saved historical XGBoost predictions (not current live predictions).')
    filename,companion=find_prediction_files(ROOT)
    if filename is None:
        st.error('XGBoost historical prediction file is missing from this folder.')
        st.code('Expected: final_project_results\\validation_v2\\test_predictions_with_baselines.csv')
        st.caption('Copy the evaluated predictions file from your existing results folder into a new project subfolder named historical_results, OR set the AIR_PROJECT_RESULTS environment variable to your real results folder. The saved data must contain xgb_predicted. No Random Forest value will be relabelled as XGBoost.')
    else:
        try:
            stamp=(filename.stat().st_mtime, companion.stat().st_mtime if companion else None)
            predictions=load_predictions(str(filename),str(companion) if companion else None,stamp)
            site=closest_historical_site(predictions,la,lo)
            if site is None:
                st.warning('No historical XGBoost test site within 50 km of this location. We will not invent an XGBoost prediction for it. Current pollutant estimates are still shown below.')
            else:
                st.write(f"**Historical test location:** {site['latitude']:.4f}, {site['longitude']:.4f} — {site['distance_km']:.1f} km from your selected location")
                st.caption('The prediction belongs to the HISTORICAL site above, not necessarily to your entered address.')
                last=historical_window(predictions,site['site'],limit=96)
                idx=st.slider('Historical forecast to inspect',1,len(last),len(last)) if len(last)>1 else 1
                chosen=last.iloc[idx-1]
                predicted=float(chosen['xgb_predicted'])
                actual=float(chosen['actual']) if 'actual' in last and pd.notna(chosen.get('actual')) else None
                a,b=st.columns(2)
                a.metric('OUR XGBOOST predicted PM2.5',f'{predicted:.2f} µg/m³')
                b.metric('Actual measured PM2.5',f'{actual:.2f} µg/m³' if actual is not None else 'Unavailable')
                st.caption(f"One-hour forecast TARGET time: **{pd.Timestamp(chosen['target_time']):%d %b %Y, %I:%M %p}** (historical dataset time; timezone not independently verified)")
                if actual is not None:
                    st.caption(f'Absolute prediction error: {abs(actual-predicted):.2f} µg/m³')
                plot=last[['target_time','xgb_predicted']+(['actual'] if 'actual' in last else [])].rename(columns={'target_time':'Time','xgb_predicted':'Our XGBoost prediction','actual':'Actual PM2.5'}).set_index('Time')
                st.line_chart(plot)
                st.caption('Our trained XGBoost historical test predictions compared with observed values. These are NOT live readings.')
                st.caption(f'Saved XGBoost results source: {filename.name}. Models are not retrained.')
        except (ValueError,OSError,KeyError,pd.errors.ParserError) as e:
            st.error('Unable to load the genuine XGBoost results: '+str(e))

# --- SECTION 5: External comparison, optional ---
with st.expander('5. Open-Meteo next-hour forecast (comparison only)', expanded=False):
    st.caption('This is NOT our trained XGBoost. It is an external model forecast.')
    if result is None or result.get('next_pm25') is None:
        st.write('External next-hour PM2.5 forecast is unavailable.')
    else:
        st.metric('Open-Meteo next-hour PM2.5', f"{result['next_pm25']:.1f} µg/m³")

with st.expander('Optional: archived government station readings (raw CSV snapshot)', expanded=False):
    try:
        station=nearest_archived_station(la,lo)
        if station is None:
            st.write('No archived station within 30 km.')
        else:
            st.write(f"{station['station']} — {station['distance_km']:.1f} km away")
            st.dataframe(station['readings'],hide_index=True,width='stretch')
            st.warning('These are raw government CSV snapshots with unverified units and averaging periods, not live sensor readings.')
    except (ValueError,RuntimeError) as e:
        st.warning(str(e))
