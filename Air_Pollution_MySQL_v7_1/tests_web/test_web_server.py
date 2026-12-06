import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn
import web_server
from fakes import FakeProviders, fake_stations


class Server:
    def __init__(self, app, port):
        self.port = port
        self.server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        for _ in range(100):
            if self.server.started:
                return self
            time.sleep(0.05)
        raise RuntimeError('server did not start')

    def __exit__(self, *a):
        self.server.should_exit = True
        self.thread.join(5)

    def get(self, path, headers=None):
        req = urllib.request.Request(f'http://127.0.0.1:{self.port}{path}', headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read() or b'null') if 'json' in r.headers.get('content-type', '') else r.read().decode(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b'null'), e.headers


@pytest.fixture(scope='module')
def srv():
    app = web_server.create_app(providers=FakeProviders(), researcher_code='letmein', station_lookup=fake_stations)
    with Server(app, 18765) as s:
        yield s


def test_health_and_meta(srv):
    assert srv.get('/api/health')[1] == {'status': 'ok'}
    _, meta, _ = srv.get('/api/meta')
    assert meta['researcher_code_required'] is True and meta['coverage_rule_km'] == 50
    assert meta['pm25_category_averaging_hours'] == 24
    assert meta['researcher_view_access'] == 'shared_code'


def test_static_site_and_headers(srv):
    status, body, headers = srv.get('/')
    assert status == 200 and '<html' in body.lower()
    assert headers['x-content-type-options'] == 'nosniff'


def test_government_overview_is_ranked(srv):
    _, data, _ = srv.get('/api/government/overview')
    pm = [a['pm25'] for a in data['areas']]
    assert pm == sorted(pm, reverse=True) and len(pm) == 14
    assert 'not computed from population' in data['selection_note']
    assert data['areas'][0]['band'] is None  # no CPCB category from current-hour value


def test_government_report(srv):
    status, data, _ = srv.get('/api/government/report?lat=28.6139&lon=77.209&name=Delhi')
    assert status == 200
    names = [p['name'] for p in data['pollutants']]
    assert names == ['PM2.5', 'PM10', 'NO₂', 'SO₂', 'O₃', 'CO', 'Dust']
    assert data['indicators'] and 'does not confirm' in data['indicators'][0]['caveat']
    assert len(data['history']['times']) == 72 == len(data['history']['series']['PM2.5'])
    assert 'not government station readings' in data['notes'][0]
    assert all(p['band'] is None for p in data['pollutants'])  # no hourly CPCB categories


def test_report_rejects_bad_input(srv):
    assert srv.get('/api/government/report?lat=abc&lon=77')[0] == 422
    assert srv.get('/api/government/report?lat=51.5&lon=-0.1')[0] == 422   # London
    assert srv.get('/api/government/report?lat=91&lon=0')[0] == 422


def test_stations_endpoint_passes_filters(srv):
    _, data, _ = srv.get('/api/government/stations?q=anand')
    assert [s['name'] for s in data['stations']] == ['Anand Vihar']


def test_citizen_inside_coverage_uses_forecast(srv):
    _, data, _ = srv.get('/api/citizen/verdict?lat=28.6139&lon=77.209')
    assert data['verdict'] == 'polluted' and data['basis'] == '24-hour modelled PM2.5 mean'
    assert data['averaging']['valid_hours'] == 24 and data['forecast']['available'] is True
    assert data['forecast']['predicted_pm25'] != data['pm25']
    _, south, _ = srv.get('/api/citizen/verdict?lat=13.0827&lon=80.2707')
    assert south['verdict'] == 'not_polluted' and south['headline'] in ('Good','Satisfactory')


def test_citizen_outside_coverage_falls_back_to_current(srv):
    # Near the Andaman Islands: inside the India box but far from every training site.
    _, data, _ = srv.get('/api/citizen/verdict?lat=11.7&lon=92.7')
    assert data['basis'] == '24-hour modelled PM2.5 mean'
    assert data['forecast']['available'] is False
    assert 'km away' in data['forecast']['reason']


def test_citizen_rejects_outside_india(srv):
    status, data, _ = srv.get('/api/citizen/verdict?lat=51.5&lon=-0.1')
    assert status == 422 and 'India' in data['error']


def test_researcher_requires_code(srv):
    status, data, _ = srv.get('/api/research/forecast?lat=28.6139&lon=77.209&pollutant=PM2.5')
    assert status == 422 and 'access code' in data['error']
    assert srv.get('/api/research/evidence', {'X-Access-Code': 'wrong'})[0] == 422
    assert srv.get('/api/research/evidence', {'X-Access-Code': 'letmein'})[0] == 200


def test_researcher_pm25_has_model_and_baselines(srv):
    _, d, _ = srv.get('/api/research/forecast?lat=28.6139&lon=77.209&pollutant=PM2.5', {'X-Access-Code': 'letmein'})
    assert d['our_model']['available'] is True
    assert d['persistence'] == d['current']
    assert d['provider_forecast'] is not None
    assert len(d['history']['times']) == len(d['history']['values']) == 72


def test_researcher_other_pollutant_has_no_model(srv):
    _, d, _ = srv.get('/api/research/forecast?lat=28.6139&lon=77.209&pollutant=NO%E2%82%82', {'X-Access-Code': 'letmein'})
    assert d['our_model']['available'] is False and 'PM2.5 only' in d['our_model']['reason']
    assert d['unit'] == 'µg/m³' and d['provider_forecast'] is not None


def test_researcher_unknown_pollutant(srv):
    assert srv.get('/api/research/forecast?lat=28.6&lon=77.2&pollutant=Lead', {'X-Access-Code': 'letmein'})[0] == 422


def test_evidence_contents(srv):
    _, d, _ = srv.get('/api/research/evidence', {'X-Access-Code': 'letmein'})
    assert [m['model'] for m in d['model_comparison']][:2] == ['Random Forest', 'XGBoost']
    assert d['anomalies']['episodes'] == 385
    assert sum(d['anomalies']['by_assessment'].values()) == 385
    assert len(d['imputation']) >= 4


def test_model_failure_degrades_gracefully():
    app = web_server.create_app(providers=FakeProviders(xgb_fails=True), researcher_code='')
    with Server(app, 18766) as s:
        _, d, _ = s.get('/api/citizen/verdict?lat=28.6139&lon=77.209')
        assert d['basis'] == '24-hour modelled PM2.5 mean'
        assert d['averaging']['available'] is True and d['forecast']['available'] is False
        assert 'timed out' in d['forecast']['reason']
        _, r, _ = s.get('/api/research/forecast?lat=28.6139&lon=77.209&pollutant=PM2.5')
        assert r['our_model']['available'] is False and 'could not run' in r['our_model']['reason']


def test_open_researcher_when_no_code_set():
    app = web_server.create_app(providers=FakeProviders(), researcher_code='')
    with Server(app, 18767) as s:
        assert s.get('/api/meta')[1]['researcher_code_required'] is False
        assert s.get('/api/meta')[1]['researcher_view_access'] == 'open'
        assert s.get('/api/research/evidence')[0] == 200
