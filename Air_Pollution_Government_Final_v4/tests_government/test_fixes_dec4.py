"""Regression checks for displayed 4 Dec issues; real browser/MySQL checked manually."""
from pathlib import Path
from unittest.mock import patch

from feature_builder import FEATURES
from live_xgboost_service import predict_xgboost, experimental_prediction

ROOT=Path(__file__).resolve().parents[1]


def test_local_model_bundle_used_before_any_render_request():
    # Requires the packaged model and dependencies from requirements_web.txt.
    values = {name: 0. for name in FEATURES}
    values.update(PM2_5_ugm3=85., PM10_ugm3=100., Temp_2m_C=28., Humidity_Percent=55.,
                  Latitude=17.385, Longitude=78.4867)
    with patch('live_xgboost_service.requests.get', side_effect=AssertionError('remote API should not be called')):
        result=predict_xgboost(values,root=ROOT)
    assert result['model']=='XGBoost'
    assert result['execution']=='local saved Joblib bundle'
    assert result['predicted_pm25_ugm3'] >= 0


def test_priority_location_selection_is_explicit_not_default_first_city():
    script=(ROOT/'web/app.js').read_text(encoding='utf-8')
    assert 'nearestPriorityIndex(places, state.location)' in script
    assert "$('#ov-priority').value = matched >= 0 ? String(matched) : 'custom'" in script
    assert "$('#ov-priority').addEventListener('change'" in script


def test_archive_does_not_pick_unrelated_first_station_for_search():
    script=(ROOT/'web/app.js').read_text(encoding='utf-8')
    assert "const locationCity = String(state.location.label" in script
    assert "if (matchingStation) $('#hi-station').value = String(matchingStation.id)" in script
    assert 'Choose a monitoring station' in script
    assert 'syncFiltersToStation();' in script


def test_map_no_longer_uses_carto_basemap():
    script=(ROOT/'web/app.js').read_text(encoding='utf-8')
    assert 'https://tile.openstreetmap.org/{z}/{x}/{y}.png' in script
    assert 'basemaps.cartocdn.com' not in script


def test_all_seven_pollutants_display_on_overview():
    script=(ROOT/'web/app.js').read_text(encoding='utf-8')
    assert "'PM2.5', 'PM10', 'NO₂', 'SO₂', 'O₃', 'CO', 'Dust'" in script
    assert 'OVERVIEW_POLLUTANTS.map' in script
