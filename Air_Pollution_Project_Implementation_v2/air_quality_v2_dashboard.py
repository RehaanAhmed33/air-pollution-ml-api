"""Research-first Streamlit dashboard. No model retraining; no fake live predictions.
Run: python -m streamlit run air_quality_v2_dashboard.py
"""
from __future__ import annotations
import os
from pathlib import Path
import numpy as np
import pandas as pd
import requests
import streamlit as st
from station_services import nearest_training_location, fetch_weather, fetch_nearby_openaq, fetch_latest_openaq

st.set_page_config(page_title='Air Quality ML Research Dashboard v2',page_icon='🌍',layout='wide')
st.title('🌍 Air Pollution Intelligence — Research Dashboard')
st.caption('Saved one-hour PM2.5 backtesting • Real weather by coordinates • Station-aware data checks')
FOLDER=Path(os.getenv('AIR_PROJECT_RESULTS',r'C:\Users\TECH-GENIUSES\final_project_results'))
VALIDATION=FOLDER/'validation_v2'
API_URL=os.getenv('AIR_ML_API_URL','https://air-pollution-ml-api.onrender.com').rstrip('/')

@st.cache_data(show_spinner=False)
def read_csv(path):return pd.read_csv(path,low_memory=False)

@st.cache_data(ttl=600,show_spinner=False)
def weather_cached(lat,lon):return fetch_weather(lat,lon)

def optional(path):
    try:return read_csv(str(path)) if path.is_file() else None
    except Exception as ex:
        st.warning(f'Could not read {path.name}: {ex}')
        return None

with st.sidebar:
    st.header('Project settings')
    st.text('Results folder:')
    st.code(str(FOLDER))
    st.markdown('[Deployed prediction API]('+API_URL+'/docs)')
    st.info('This dashboard DOES NOT retrain models. Live forecasts are only available when strict input checks pass.')

tab1,tab2,tab3,tab4,tab5=st.tabs(['📊 Model evaluation','🔎 Flagged episodes','📍 Stations & weather','☁️ API status','📋 Integrity'])
with tab1:
    st.subheader('Chronological test-period evaluation')
    metrics=optional(VALIDATION/'metrics_same_rows.csv')
    available=optional(VALIDATION/'metrics_available_rows.csv')
    if metrics is None:
        st.warning('Run evaluate_saved_results.py once. Saved test results and seasonal baseline will appear here.')
        st.code('python evaluate_saved_results.py --results "C:\\Users\\TECH-GENIUSES\\final_project_results"')
    else:
        st.caption('All displayed methods evaluated on the SAME available target rows. Separate file holds available-row metrics.')
        st.dataframe(metrics,use_container_width=True,hide_index=True)
        if available is not None:
            with st.expander('Coverage and scores on all available rows'):
                st.dataframe(available,use_container_width=True,hide_index=True)
    results=optional(VALIDATION/'test_predictions_with_baselines.csv')
    if results is not None:
        s=sorted(results['site'].dropna().astype(str).unique().tolist())
        chosen=st.selectbox('Monitoring coordinate / site ID',s)
        d=results[results['site'].astype(str)==chosen].copy()
        d['target_time']=pd.to_datetime(d['target_time'],errors='coerce')
        d=d.sort_values('target_time')
        maxrows=st.slider('Last forecast points to plot',100,1200,300,step=100)
        cols=[x for x in ('actual','predicted','persistence_pred','seasonal_pred','xgb_predicted') if x in d]
        if len(d):
            st.line_chart(d.set_index('target_time')[cols].tail(maxrows))
            st.caption('Historical replay, NOT current live forecasting. Seasonal naive = actual PM2.5 at target hour one day earlier.')
        st.download_button('Download evaluated predictions',data=results.to_csv(index=False),file_name='evaluated_predictions.csv',mime='text/csv')

with tab2:
    st.subheader('Previously flagged pollution episodes')
    episode_source=next((p for p in [FOLDER/'anomaly_episodes_final.csv',FOLDER/'anomaly_episodes.csv',FOLDER/'anomaly_episodes(1).csv'] if p.is_file()),None)
    episodes=optional(episode_source) if episode_source else None
    if episodes is None:
        st.warning('Add anomaly_episodes_final.csv to the results folder to show final episode interpretation.')
    else:
        if episode_source.name!='anomaly_episodes_final.csv':
            st.warning('Displaying non-final anomaly episode file: '+episode_source.name+'. Do not present its count as final.')
        a=episodes['assessment'].fillna('Unassessed').value_counts() if 'assessment' in episodes else pd.Series(dtype=int)
        m1,m2=st.columns(2)
        m1.metric('Flagged episodes in selected file',len(episodes))
        m2.metric('Possible data limitations',int(a.get('Possible data limitation',0)))
        if not a.empty:st.bar_chart(a)
        st.dataframe(episodes.head(1000),use_container_width=True,hide_index=True)
        st.caption('Flags are statistical candidates; they do not prove a real-world pollution event without supporting evidence.')
    flags=next((p for p in [FOLDER/'flagged_observations_final.csv',FOLDER/'flagged_observations_recalibrated.csv'] if p.is_file()),None)
    if flags:
        d=optional(flags)
        if d is not None:
            st.metric('Flagged observations in selected file',len(d))
            st.caption('Source: '+flags.name)

with tab3:
    st.subheader('Location, nearby stations, and current weather')
    st.caption('Nearest TRAINING coordinates are not automatically verified as CPCB stations. OpenAQ station information requires your own API key.')
    a,b=st.columns(2)
    lat=a.number_input('Latitude',value=17.385,format='%.5f',min_value=-90.,max_value=90.)
    lon=b.number_input('Longitude',value=78.4867,format='%.5f',min_value=-180.,max_value=180.)
    if st.button('Check coverage and fetch current weather',type='primary'):
        cat=VALIDATION/'trained_coordinate_catalog.csv'
        if cat.is_file():
            try:
                site=nearest_training_location(lat,lon,cat)
                st.write('Nearest evaluated location:',site)
                if not site['within_50km']:st.error('No operational prediction: >50 km from training-site coverage.')
            except (ValueError,RuntimeError) as ex:st.warning(str(ex))
        else:st.warning('Training location catalogue absent; run evaluate_saved_results.py first.')
        try:
            w=weather_cached(lat,lon)
            st.success('Weather API returned latest modelled conditions')
            st.write('Weather timestamp (IST):',w['time_ist'])
            st.dataframe(pd.DataFrame([w['values']]),use_container_width=True,hide_index=True)
            st.caption(w['source'])
        except (ValueError,RuntimeError,requests.RequestException) as ex:
            st.error('Weather unavailable: '+str(ex))
    st.divider()
    key=os.getenv('OPENAQ_API_KEY','')
    try:key=key or st.secrets.get('OPENAQ_API_KEY','')
    except Exception:pass
    if not key:st.info('Set OPENAQ_API_KEY in the environment to enable OpenAQ station discovery. Do not post your API key publicly.')
    elif st.button('Find stations listed by OpenAQ (20 km)'):
        try:
            stations=fetch_nearby_openaq(lat,lon,api_key=key)
            st.session_state['openaq_stations']=stations
        except (ValueError,RuntimeError) as ex:st.error(str(ex))
    stations=st.session_state.get('openaq_stations')
    if stations:
        table=pd.DataFrame(stations)
        st.dataframe(table,use_container_width=True,hide_index=True)
        st.caption('Listed providers must be checked individually; a station nearby is not necessarily a CPCB station or a training site.')
        options=[s for s in stations if s.get('id') is not None]
        if options:
            which=st.selectbox('Station latest-data preview',range(len(options)),format_func=lambda i:f"{options[i]['name']} ({options[i]['distance_km']} km)")
            if st.button('Fetch latest station values (display only)'):
                try:
                    measurements=fetch_latest_openaq(options[which]['id'],api_key=key)
                    st.dataframe(pd.DataFrame(measurements),use_container_width=True,hide_index=True)
                    st.warning('These latest values may have different averaging windows and DO NOT provide 168 hours of history. Not automatically used for forecasts.')
                except (ValueError,RuntimeError) as ex:st.error(str(ex))

with tab4:
    st.subheader('Deployed XGBoost API')
    st.markdown(f'[Open FastAPI documentation]({API_URL}/docs)')
    if st.button('Check model health'):
        try:
            r=requests.get(API_URL+'/health',timeout=(5,35));r.raise_for_status()
            st.json(r.json())
        except requests.RequestException as ex:st.error('API unavailable / cold start: '+str(ex))
    if st.button('Run SYNTHETIC API example'):
        try:
            r=requests.get(API_URL+'/example',timeout=(5,35));r.raise_for_status()
            sample=r.json()
            pred=requests.post(API_URL+'/predict',json=sample,timeout=(5,35));pred.raise_for_status()
            st.json(pred.json())
            st.warning('Synthetic demo prediction only. Not a live pollution measurement or forecast.')
        except (requests.RequestException,ValueError) as ex:st.error(str(ex))
    st.info('Full live forecast needs verified station pollutant measurements, same-station 168-hour contiguous PM2.5 history, weather and location coverage. The API refuses incompatible inputs.')

with tab5:
    st.subheader('Scientific safeguards')
    st.markdown('''- **Strict time order:** all historical inputs must precede the target; no future information.
- **Same-row comparison:** model, persistence and 24-hour seasonal baseline share one test subset.
- **Verified inputs:** latest station summaries are not assumed to be hourly history.
- **Coverage flag:** 50 km from evaluated training coordinates is a conservative project cutoff, not an accuracy guarantee.
- **Units:** PM2.5, PM10, CO, NO₂, SO₂, O₃, and dust all use µg/m³; CO reported in mg/m³ requires ×1000. Averaging windows must also match.
- **Model compatibility:** the saved XGBoost's ordered 32-feature schema is always used.
- **Outage behavior:** historical research continues if weather/OpenAQ/Render is unavailable.
- **Integrity:** no retraining or editing of original model artifacts.''')
    audit=VALIDATION/'audit.json'
    if audit.is_file():st.json(audit.read_text(encoding='utf-8'))
    else:st.info('Run the evaluator to generate the audit report.')
