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
from pollution_sources import fetch_cpcb_nearby, fetch_modelled_air_quality, normalize_cpcb_csv_snapshot

st.set_page_config(page_title='Air Quality ML Research Dashboard v3',page_icon='🌍',layout='wide')
st.title('🌍 Air Pollution Intelligence — Research Dashboard')
st.caption('Historical ML validation • Station-reported pollutant summaries • Modelled air-quality comparison • Honest input checks')
FOLDER=Path(os.getenv('AIR_PROJECT_RESULTS',r'C:\Users\TECH-GENIUSES\final_project_results'))
VALIDATION=FOLDER/'validation_v2'
API_URL=os.getenv('AIR_ML_API_URL','https://air-pollution-ml-api.onrender.com').rstrip('/')

@st.cache_data(show_spinner=False)
def read_csv(path):return pd.read_csv(path,low_memory=False)

@st.cache_data(ttl=600,show_spinner=False)
def weather_cached(lat,lon):return fetch_weather(lat,lon)

@st.cache_data(ttl=900,show_spinner=False)
def cpcb_cached(lat,lon,radius,state,city,_api_key):
    return fetch_cpcb_nearby(lat,lon,api_key=_api_key,radius_km=radius,
                             state_filter=state,city_filter=city)

@st.cache_data(ttl=900,show_spinner=False)
def modelled_cached(lat,lon):
    return fetch_modelled_air_quality(lat,lon)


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


    st.divider()
    st.subheader("CPCB-sourced pollutant summaries")
    st.caption(
        "OGD India's CPCB-sourced feed can list station-reported pollution summaries. "
        "The station operator, averaging period and 168-hour hourly history are NOT "
        "verified from this feed; display only, not automatic XGBoost inputs."
    )
    cpcb_key = os.getenv("DATA_GOV_IN_API_KEY", "").strip() or os.getenv("DATAGOV_API_KEY", "").strip()
    try:
        cpcb_key = cpcb_key or st.secrets.get("DATA_GOV_IN_API_KEY", "")
    except Exception:
        pass
    max_station_km = st.slider("Monitoring station radius (km)", min_value=5,
                               max_value=50, value=25, step=5)
    if not cpcb_key:
        st.info(
            "For measured CPCB-sourced data, configure DATA_GOV_IN_API_KEY "
            "in your Anaconda Prompt or Streamlit secrets. "
            "You can still view the separately labelled modelled estimates below."
        )
        st.markdown("[CPCB data resource on India's Open Government Data portal]"
                    "(https://www.data.gov.in/resource/real-time-air-quality-index-various-locations)")
    state_filter = st.text_input("State filter (exact OGD name)", value="Telangana",
                                 help="Narrows government API requests. Change when you select another state.")
    city_filter = st.text_input("City filter (optional)", value="",
                                help="Use only if the state query is too large; it excludes nearby stations in other cities.")
    st.caption("Search covers the selected state/city only. A missing station does not prove no station exists nearby.")
    if st.button("Fetch CPCB-sourced monitoring station readings", disabled=not bool(cpcb_key)):
        query = (round(lat, 5), round(lon, 5), max_station_km, state_filter, city_filter)
        try:
            with st.spinner("Fetching government-source station summaries..."):
                matches = cpcb_cached(lat, lon, max_station_km, state_filter, city_filter, cpcb_key)
            st.session_state["cpcb_query"] = query
            st.session_state["cpcb_matches"] = matches
            if not matches:
                st.warning("No stations in the selected geographic and state/city filters; this does not prove none exist elsewhere.")
        except (ValueError, RuntimeError) as ex:
            st.session_state.pop("cpcb_matches", None)
            st.error(str(ex))
    query = (round(lat, 5), round(lon, 5), max_station_km, state_filter, city_filter)
    matches = st.session_state.get("cpcb_matches", []) if st.session_state.get("cpcb_query") == query else []
    st.divider()
    st.markdown("**Alternative when the live API times out: upload the CSV from data.gov.in**")
    st.caption("Open the same official CPCB dataset and use Download → CSV. This is a dated "
               "government-published snapshot, NOT a live connection or 168-hour history.")
    snapshot = st.file_uploader("CPCB dataset CSV (optional)", type=["csv"], key="cpcb_offline_csv")
    offline_matches = []
    if snapshot is not None:
        try:
            if snapshot.size > 20_000_000:
                st.error("CSV exceeds 20 MB; export a smaller regional snapshot from the portal.")
            else:
                uploaded = pd.read_csv(snapshot, dtype=str, low_memory=False)
                uploaded.columns = [str(c).strip().lower().replace(" ", "_") for c in uploaded.columns]
                required = {"station", "pollutant_id", "pollutant_avg"}
                missing = sorted(required - set(uploaded.columns))
                if missing:
                    st.error("CSV has missing fields: " + ", ".join(missing))
                elif len(uploaded) > 100_000:
                    st.error("CSV exceeds 100,000 rows; select a smaller export.")
                else:
                    records = uploaded.fillna("").to_dict(orient="records")
                    offline_matches, unlocated_no_city = normalize_cpcb_csv_snapshot(
                        records, lat, lon, radius_km=max_station_km,
                        state_filter=state_filter, city_filter=city_filter, limit=12)
                    st.info(f"Loaded {len(uploaded):,} uploaded snapshot records; "
                            f"{len(offline_matches)} station groups displayed. "
                            "An uploaded file is not verified live data.")
                    if unlocated_no_city:
                        st.warning("Some CSV rows lack valid coordinates. Enter an exact City filter "
                                   "(for example Hyderabad) to inspect them by name. "
                                   "They will NOT be considered geographically nearby.")
        except (ValueError, TypeError, UnicodeDecodeError) as ex:
            st.error("Could not parse the uploaded CPCB CSV: " + str(ex))
    source_name = "Live government API response"
    if offline_matches:
        matches = offline_matches
        source_name = "Uploaded government CSV snapshot"
    if matches:
        st.success(f"Found {len(matches)} station groups — {source_name}")
        choices = pd.DataFrame([
            {"Station": x["name"], "City": x["city"], "State": x["state"],
             "Distance km": x["distance_km"] if x["distance_km"] is not None else "unknown",
             "Pollutants reported": len(x["measurements"])}
            for x in matches
        ])
        st.dataframe(choices, width="stretch", hide_index=True)
        selection = st.selectbox(
            "Inspect station pollutant readings", range(len(matches)),
            format_func=lambda i: (f"{matches[i]['name']} — {matches[i]['distance_km']} km"
                                   if matches[i]["distance_km"] is not None
                                   else f"{matches[i]['name']} — distance unknown"),
        )
        selected = matches[selection]
        rows = [
            {"Pollutant": p, "Raw value": m["raw_value"], "Reported unit": m["raw_unit"],
             "Converted (µg/m³)": m["value_ugm3"],
             "Reported timestamp": m["reported_at"],
             "Unit validation": m["unit_status"],
             "Averaging": m["averaging_period"]}
            for p, m in sorted(selected["measurements"].items())
        ]
        if rows:
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        else:
            st.warning("No supported pollutant concentrations were available at this station.")
        st.warning(
            "These measurements are not a confirmed one-hour station series. "
            "Missing dust, incompatible units or unknown averaging periods cannot be silently filled. "
            "A live model forecast is still blocked."
        )
        if selected["latitude"] is not None and selected["longitude"] is not None:
            try:
                st.map(pd.DataFrame([
                    {"latitude": lat, "longitude": lon},
                    {"latitude": selected["latitude"], "longitude": selected["longitude"]},
                ]), zoom=10)
                st.caption("Map includes the selected coordinate and reported station coordinate.")
            except Exception:
                pass
        else:
            st.warning("Station coordinates were absent from the CSV. "
                       "This is a city-matched display only; no geographic distance or forecast eligibility is claimed.")

    st.divider()
    st.subheader("Optional air-quality model comparison (not measured)")
    if st.button("Fetch modelled air-quality estimates (no API key)"):
        try:
            with st.spinner("Fetching CAMS modelled pollution levels..."):
                modelled = modelled_cached(lat, lon)
            st.session_state["modelled_query"] = (round(lat, 5), round(lon, 5))
            st.session_state["modelled_aq"] = modelled
        except (ValueError, RuntimeError) as ex:
            st.error(str(ex))
    modelled = (st.session_state.get("modelled_aq")
                if st.session_state.get("modelled_query") == (round(lat, 5), round(lon, 5))
                else None)
    if modelled:
        st.warning(
            "MODELLED ESTIMATES — not CPCB/SPCB measurements and not validation "
            "that your trained model works on live data."
        )
        st.write("Model timestamp (IST):", modelled.get("timestamp_ist"))
        st.caption(modelled.get("source", "Open-Meteo CAMS"))
        st.dataframe(pd.DataFrame(modelled["measurements"]), width="stretch", hide_index=True)
        st.caption(
            "The modelled 'dust' variable has its own physical definition "
            "and may not match the Dust column from your training dataset. "
            "No automatic prediction is made from these values."
        )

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
