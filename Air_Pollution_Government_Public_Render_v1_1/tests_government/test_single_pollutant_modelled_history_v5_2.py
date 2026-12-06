"""Government V5.2 UI and modelled-vs-archived series integrity checks."""
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from simple_location_service import parse_air_quality
from web_api import app
from web_data import live_air

ROOT = Path(__file__).resolve().parents[1]


def sample_payload():
    hours = [f"2026-12-06T{h:02d}:00" for h in range(9, 14)]
    keys = ("pm2_5", "pm10", "carbon_monoxide", "nitrogen_dioxide",
            "sulphur_dioxide", "ozone", "dust")
    return {
        "current": {"time": "2026-12-06T12:00", **{k: 15 for k in keys}},
        "current_units": {k: "µg/m³" for k in keys},
        "hourly": {"time": hours, **{k: [10, 12, 13, 18, 999] for k in keys}},
        "hourly_units": {k: "µg/m³" for k in keys},
    }


def test_hourly_modelled_all_seven_pollutants_excludes_provider_future():
    p = parse_air_quality(sample_payload())
    assert set(p["hourly_modelled"]) == {"PM2.5", "PM10", "CO", "NO₂", "SO₂", "O₃", "Dust"}
    for key, times in p["hourly_modelled"].items():
        assert len(times) == 4
        assert max(x["time"] for x in times) <= "2026-12-06T12:00:00"
        assert times[0]["value"] == 10.0
        assert all(x["value"] != 999.0 for x in times)
    assert p["next_pm25"] == 999.0  # provider future is deliberately distinct


def test_missing_hourly_value_creates_null_gap_not_fabricated_trend():
    payload = sample_payload()
    payload["hourly"]["ozone"][1] = None
    p = parse_air_quality(payload)
    assert p["hourly_modelled"]["O₃"][1]["value"] is None
    assert p["hourly_modelled"]["O₃"][2]["value"] == 13.0


def test_live_api_exposes_modelled_history_with_correct_provenance():
    air = parse_air_quality(sample_payload())
    with patch("simple_location_service.get_air_quality", return_value=air):
        response = TestClient(app).get("/api/live?lat=17.385&lon=78.4867")
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["hourly_modelled"]["NO₂"][0]["value"] == 10.0
    assert "not CPCB station measurements" in result["historical_source_note"]
    assert "Modelled" in result["source_type"]


def test_archived_view_has_one_pollutant_picker_and_modelled_chart():
    js = (ROOT / "web/app.js").read_text(encoding="utf-8")
    from_ = js.index("async function renderHistorical(")
    until = js.index("/* ================= 5. COMPARISON", from_)
    section = js[from_:until]
    assert 'id="hi-pollutant"' in section
    assert 'id="hi-pols"' not in section
    assert 'type="checkbox"' not in section
    assert "const hourly = live.hourly_modelled || {}" in section
    assert "granularity: 'raw'" in section
    assert "A single archived date cannot establish whether pollution rose or fell." in section
    assert "spanGaps: false" in section
    assert 'id="hi-start"' not in section
    assert 'id="hi-end"' not in section
    assert 'const archiveUrl = `/api/stations/${stationId}/readings`' in section
    assert "qs({ pollutant, granularity: 'raw' })" in section
    assert "qs({ station_id: station, pollutant })" in section


def test_gov_overview_contains_source_indicators_not_duplicate_page():
    js = (ROOT / "web/app.js").read_text(encoding="utf-8")
    assert "{ id: 'live'," not in js
    assert "live: renderLive" not in js
    assert "id=\"ov-indicators\"" in js
    assert "Possible indicators, not confirmed causes." in js
    assert 'id="loc-input"' in (ROOT / "web/index.html").read_text(encoding="utf-8")
