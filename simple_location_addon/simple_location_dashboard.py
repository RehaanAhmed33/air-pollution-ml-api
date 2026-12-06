"""Simple location-first experience; preserves all existing V3.2 dashboard features.

Launch: python -m streamlit run simple_location_dashboard.py
"""
from __future__ import annotations
from pathlib import Path
import altair as alt
import pandas as pd
import streamlit as st
from simple_location_service import (
    geocode_india, get_air_quality, unusual_hourly_changes,
    nearest_archived_station,
)

st.set_page_config(page_title='Air Pollution — Location Dashboard', page_icon='🌍', layout='wide')
st.title('🌍 Air Pollution — Search a Location')
st.write('Enter a location to see pollutant values, a **next-hour PM2.5 forecast**, and a graph of pollution increases and decreases.')

@st.cache_data(ttl=3600, show_spinner=False)
def locate_city(name):
    return geocode_india(name)

@st.cache_data(ttl=900, show_spinner=False)
def load_air(lat, lon):
    return get_air_quality(lat, lon)

with st.form('location_search'):
    location_kind = st.radio('Location type', ['City or area', 'Latitude and longitude'], horizontal=True)
    if location_kind == 'City or area':
        city = st.text_input('Enter an Indian city or area', value='Delhi', placeholder='e.g., Hyderabad, Delhi, Mumbai')
    else:
        col1, col2 = st.columns(2)
        with col1:
            latitude = st.number_input('Latitude', min_value=-90.0, max_value=90.0, value=17.3850, format='%.5f')
        with col2:
            longitude = st.number_input('Longitude', min_value=-180.0, max_value=180.0, value=78.4867, format='%.5f')
    search = st.form_submit_button('Find pollution data', type='primary')

if search:
    st.session_state.pop('selected_location', None)
    st.session_state.pop('places', None)
    try:
        if location_kind == 'City or area':
            matches = locate_city(city)
            if not matches:
                st.error('No matching Indian place was found. Try a nearby city or enter coordinates.')
            else:
                st.session_state['places'] = matches
        else:
            st.session_state['selected_location'] = {'label': f'{latitude:.5f}, {longitude:.5f}', 'latitude': latitude, 'longitude': longitude}
    except (ValueError, RuntimeError) as ex:
        st.error(str(ex))

places = st.session_state.get('places')
if places:
    if len(places) > 1:
        idx = st.selectbox('Select the correct location', list(range(len(places))), format_func=lambda i: places[i]['label'])
        if st.button('Show this location'):
            st.session_state['selected_location'] = places[idx]
    else:
        st.session_state['selected_location'] = places[0]

place = st.session_state.get('selected_location')
if place:
    la, lo = float(place['latitude']), float(place['longitude'])
    st.subheader('📍 ' + place['label'])
    st.caption(f'Coordinates: {la:.5f}, {lo:.5f}')
    try:
        with st.spinner('Fetching hourly pollution data...'):
            result = load_air(round(la, 5), round(lo, 5))
    except (ValueError, RuntimeError) as ex:
        st.error(f'Could not display air-quality results: {ex}')
        st.info('No values have been invented. Try again later or use the saved government database.')
        result = None

    if result:
        st.info('**Source:** Open-Meteo/CAMS air-quality model. These are estimated concentrations, not readings from a CPCB sensor. The forecast below is **NOT** from our trained XGBoost model.')
        st.caption(f"Model current time: {result['current_time']} (IST) · All concentrations: µg/m³")
        st.subheader('1. Pollutant values')
        values = result['values']
        order = ['PM2.5', 'PM10', 'CO', 'NO₂', 'SO₂', 'O₃', 'Dust']
        for start in (0, 4):
            fields = order[start:start + 4]
            columns = st.columns(len(fields))
            for column, name in zip(columns, fields):
                with column:
                    val = values.get(name)
                    st.metric(name, 'Unavailable' if val is None else f'{val:,.1f}', help='Model-estimated µg/m³. Not a verified CPCB measurement.')

        st.subheader('2. PM2.5 — next-hour forecast')
        predicted, current = result['next_pm25'], values.get('PM2.5')
        if predicted is None:
            st.warning('The air-quality provider has no valid one-hour-ahead PM2.5 forecast for this location.')
        else:
            diff = predicted - current if current is not None else None
            st.metric('Forecast PM2.5 (µg/m³)', f'{predicted:,.1f}', delta=f'{diff:+.1f} µg/m³' if diff is not None else None, delta_color='inverse')
            st.caption(f"Forecast time: {result['next_hour'].replace('T', ' ')} IST · **Open-Meteo model forecast (not project XGBoost)**")

        st.subheader('3. PM2.5 increases and decreases')
        changes, threshold = unusual_hourly_changes(result['past'])
        if changes.empty:
            st.warning('Not enough consecutive past hourly values to calculate changes.')
        else:
            window = changes.tail(48)
            chart = alt.Chart(window).mark_bar().encode(
                x=alt.X('time:T', title='Time (IST)'),
                y=alt.Y('change:Q', title='Change from previous hour (µg/m³)'),
                color=alt.Color('direction:N', scale=alt.Scale(
                    domain=['Increase', 'Decrease', 'No change'],
                    range=['#D94841', '#1D9E75', '#89919A']
                ), legend=alt.Legend(title='Direction')),
                tooltip=[alt.Tooltip('time:T', title='Time'), alt.Tooltip('change:Q', format='+.1f'), 'direction:N', 'unusual:N']
            )
            st.altair_chart(chart.properties(height=320), width='stretch')
            if threshold is not None:
                unusual = window[window['unusual']]
                st.caption(f"Red bars = PM2.5 increases; green bars = decreases. {len(unusual)} larger changes were flagged using a simple threshold of {threshold:.1f} µg/m³. They are **not confirmed pollution incidents or sensor faults**.")
            else:
                st.caption('Red = increases, green = decreases. Not enough recent hourly changes to assess unusual jumps reliably.')

    # Government records are shown separately; missing units/averaging prevent ML use.
    database = Path(__file__).resolve().parent / 'data' / 'air_pollution_monitoring.db'
    with st.expander('Optional: nearest saved government monitoring station (raw CSV snapshot)'):
        try:
            station = nearest_archived_station(la, lo, database)
        except ValueError as ex:
            st.warning(str(ex))
            station = None
        if station is None:
            st.info('No saved government CSV monitoring station within 30 km. The values above still come from Open-Meteo.')
        else:
            st.write(f"**{station['station']}** — {station['distance_km']} km away · {station['city']}, {station['state']}")
            st.dataframe(station['readings'].rename(columns={
                'pollutant': 'Pollutant', 'raw_avg': 'Raw reported average', 'source_time': 'Source time', 'imported_at': 'Imported at'
            }), hide_index=True, width='stretch')
            st.warning('These are archived government-published CSV averages, with **unverified units and averaging period**, not a live sensor feed. Do not compare their numeric magnitudes directly to the model estimates above.')

st.divider()
st.caption('Historical Random Forest/XGBoost model results and 385 flagged research episodes remain in the original V3.2 research dashboard. A genuine live XGBoost forecast needs compatible station measurements and 168 hours of verified history.')
