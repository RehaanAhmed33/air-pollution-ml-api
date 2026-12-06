"""Government location-search regression tests, no live MySQL or external API."""
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import web_api as web
import web_data as data

@contextmanager
def fake_db():
    yield object()

SAMPLE = [
    {'id': 12, 'name': 'Bollaram Industrial Area, Hyderabad - TSPCB',
     'city': 'Hyderabad', 'state': 'Telangana', 'latitude': 17.518, 'longitude': 78.383},
    {'id': 13, 'name': 'Somajiguda, Hyderabad - TSPCB',
     'city': 'Hyderabad', 'state': 'Telangana', 'latitude': 17.417094, 'longitude': 78.457437},
    {'id': 14, 'name': 'Station Without Coordinates', 'city': 'Hyderabad',
     'state': 'Telangana', 'latitude': None, 'longitude': None},
]

def test_hyd_includes_city_reference_and_station_choices():
    with patch('web_data.database', fake_db), patch('web_data.query', return_value=SAMPLE):
        places = data.location_suggestions('hyd')
    assert len(places) >= 3
    assert places[0]['type'] == 'city_reference'
    assert any(p['type'] == 'archived_station' and 'Somajiguda' in p['label'] for p in places)
    assert all(p['latitude'] is not None for p in places)
    assert all(-90 <= p['latitude'] <= 90 and -180 <= p['longitude'] <= 180 for p in places)

def test_station_choices_label_archive_not_live_sensor():
    with patch('web_data.database', fake_db), patch('web_data.query', return_value=SAMPLE[:1]):
        choices = data.location_suggestions('hyd')
    station = next(p for p in choices if p['type'] == 'archived_station')
    assert station['source'] == 'CPCB/OGD imported station coordinates'
    assert '(archived station)' in station['label']

def test_mysql_unavailable_still_offers_curated_cities():
    with patch('web_data.database', side_effect=RuntimeError('offline')):
        choices = data.location_suggestions('hyd')
    assert choices and choices[0]['type'] == 'city_reference'

def test_blank_and_short_input():
    assert data.location_suggestions('h') == []
    assert data.location_suggestions('  ') == []

def test_uses_bound_sql_params_not_string_interpolation():
    called = []
    def spy(con, sql, params):
        called.append((sql, params))
        return []
    with patch('web_data.database', fake_db), patch('web_data.query', side_effect=spy):
        data.location_suggestions("hyd%'_")
    assert called
    sql, params = called[0]
    assert 'LIKE %s' in sql
    assert len(params) == 3
    assert all(isinstance(x, str) for x in params)

def test_endpoint_routes_to_local_choices():
    client = TestClient(web.app)
    with patch('web_data.location_suggestions', return_value=[{'label': 'Hyderabad',
          'latitude':17.385, 'longitude':78.4867,'type':'city_reference'}]):
        r=client.get('/api/locations/suggest',params={'q':'hyd'})
    assert r.status_code == 200
    assert r.json()['places'][0]['type'] == 'city_reference'

def test_frontend_picker_stores_coordinate_type_and_shows_disclaimer():
    js = (Path(__file__).resolve().parents[1] / 'web' / 'app.js').read_text()
    assert "api('/api/locations/suggest'" in js
    assert "forecastMap.on('click'" in js
    assert "forecastPin.on('dragend'" in js
    assert "type: 'map_point'" in js
    assert 'city-wide PM2.5 average' in js
    assert 'Forecast coordinate:' in js
    assert "locationPrecisionNote(L)" in js

def test_selection_does_not_auto_pick_geocoded_first_result():
    js = (Path(__file__).resolve().parents[1] / 'web' / 'app.js').read_text()
    assert 'Always require explicit selection' in js
    assert 'drawTopSuggestions(places.map' in js

def test_selected_archive_station_id_survives_location_change():
    js = (Path(__file__).resolve().parents[1] / 'web' / 'app.js').read_text()
    assert 'station_id: place.station_id || null' in js
    assert 'Number(station.id) === Number(state.location.station_id)' in js
    assert 'samePoint' in js
