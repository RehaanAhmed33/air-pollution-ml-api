"""Government-only acceptance tests: no network/MySQL access required."""
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

import web_api
import web_data as wd

ROOT = Path(__file__).resolve().parents[1]


def test_government_only_frontend_title_and_sections():
    html = (ROOT / 'web/index.html').read_text(encoding='utf-8')
    app = (ROOT / 'web/app.js').read_text(encoding='utf-8')
    assert 'Government monitoring & decision support' in html
    assert 'Civilian' not in html and 'Researcher' not in html
    assert 'Government Overview' in app
    assert 'Government Investigation Notes' in app
    assert 'Possible pollution-source indicators' in app
    assert 'role selector' not in html.lower()


def test_fixed_priority_areas_are_not_claimed_to_be_density_ranking():
    result = wd.priority_areas()
    assert len(result['areas']) == 14
    assert any(p['name'] == 'Hyderabad' for p in result['areas'])
    assert len({p['id'] for p in result['areas']}) == 14
    assert 'not a population-density ranking' in result['definition']


def test_indicators_are_possible_not_confirmed():
    x = wd.source_pattern_assessment(
        {'PM2.5': 153, 'PM10': 231, 'CO': 2700, 'NO₂': 110,
         'SO₂': 100, 'O₃': 90, 'Dust': 30},
        {'Wind_Speed_10m_kmh': 2.5, 'Precipitation_mm': 0})
    ids = [r['id'] for r in x['indicators']]
    assert 'traffic' in ids and 'industry' in ids and 'stagnation' in ids
    assert 'not confirmed causes' in x['disclaimer']
    assert all('CPCB category cutoffs' in row['caveat'] for row in x['indicators'])


def test_ozone_hint_requires_explicit_solar_context():
    vals = {'PM2.5': 20, 'PM10': 30, 'O₃': 180}
    x = wd.source_pattern_assessment(vals, {'Shortwave_Radiation_Wm2': 400})
    assert 'ozone' in [r['id'] for r in x['indicators']]


def test_missing_weather_does_not_invent_stagnation_or_sunlight():
    x = wd.source_pattern_assessment({'PM2.5': 120, 'PM10': 190, 'O₃': 200})
    ids = [r['id'] for r in x['indicators']]
    assert 'stagnation' not in ids and 'ozone' not in ids


def test_one_hour_forecast_rejected_outside_india_without_network():
    from live_xgboost_service import InputUnavailable
    with patch('live_xgboost_service.experimental_prediction') as predict:
        with pytest.raises(InputUnavailable, match='India'):
            wd.predict_location(51.5,-0.1)
        predict.assert_not_called()


def test_one_hour_forecast_rejected_more_than_50km_without_network():
    from live_xgboost_service import InputUnavailable
    with patch('live_xgboost_service.nearest_training_site', return_value={
        'distance_km': 73.1, 'outside_evaluated_coverage': True,
    }), patch('live_xgboost_service.experimental_prediction') as predict:
        with pytest.raises(InputUnavailable, match='50 km'):
            wd.predict_location(17.385,78.4867)
        predict.assert_not_called()


def test_forecast_preserved_for_in_coverage_location():
    payload = {
        'inference': {'predicted_pm25_ugm3': 100., 'model': 'XGBoost', 'execution': 'mock'},
        'observation': {'PM2_5_ugm3': 110.},
        'features': {'PM2_5_ugm3': 110.},
        'anchor_time_ist': '2026-12-04T13:00',
        'target_time_ist': '2026-12-04T14:00',
        'site_coverage': {'distance_km': 1.0,'outside_evaluated_coverage': False},
        'recent_modelled_pm25_ugm3': [105,110],
    }
    with patch('live_xgboost_service.nearest_training_site', return_value={
        'distance_km': 1.0, 'outside_evaluated_coverage': False,
    }), patch('live_xgboost_service.experimental_prediction',return_value=payload):
        result=wd.predict_location(17.385,78.4867)
        assert result['predicted_pm25_ugm3'] == 100.
        assert result['predicted_change'] == -10.
        assert 'Experimental' in result['disclaimer']


def test_government_api_and_frontend_smoke():
    client=TestClient(web_api.app)
    resp=client.get('/')
    assert resp.status_code == 200
    assert 'Government Air Pollution Intelligence' in resp.text
    q=client.get('/api/government/priority-areas')
    assert q.status_code == 200 and len(q.json()['areas']) == 14
    info=client.post('/api/government/possible-sources',json={
        'values': {'PM2.5':10,'PM10':20,'CO':300,'NO₂':3,'SO₂':2,'O₃':20,'Dust':0}})
    assert info.status_code == 200
    assert info.json()['indicators'][0]['id'] == 'none'
    assert 'modelled' in info.json()['disclaimer']


def test_invalid_pattern_payload_refused():
    client=TestClient(web_api.app)
    x=client.post('/api/government/possible-sources',json={'values':{'PM2.5':'banana'}})
    assert x.status_code == 422


def test_report_uses_real_saved_artifacts_and_archived_bundle_present():
    status=wd.system_status()
    assets={a['id']:a['available'] for a in status['artifacts']}
    assert assets['shap'] and assets['kmeans'] and assets['xgboost_model'] and assets['anomaly_review']
    assert (ROOT/'ml_artifacts'/'xgboost_advanced.joblib').is_file()


def test_live_my_sql_credentials_are_not_shipped():
    assert not (ROOT/'.env').exists()
    assert not (ROOT/'.streamlit'/'secrets.toml').exists()

