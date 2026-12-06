"""V5 regression checks for the single Government location search."""
from pathlib import Path
from unittest.mock import patch
import sqlite3
import web_data

ROOT = Path(__file__).resolve().parents[1]


def test_only_one_named_location_search_on_air_quality_page():
    js = (ROOT / "web/app.js").read_text(encoding="utf-8")
    html = (ROOT / "web/index.html").read_text(encoding="utf-8")
    assert 'id="loc-input"' in html
    assert 'id="lv-city"' not in js
    assert 'id="lv-search"' not in js
    assert "api('/api/locations/suggest'" in js
    assert "api('/api/geocode'" in js
    assert "if (local.length)" in js
    assert "drawTopSuggestions(local" in js
    assert "{ id: 'live'," not in js  # Former duplicate page now merged into Government Overview
    assert "'manual_coordinates'" in js  # Forecast map/manual input remains


def test_map_preserves_filters_without_second_geocoding_search():
    js = (ROOT / "web/app.js").read_text(encoding="utf-8")
    assert 'id="mp-city"' in js
    assert 'id="mp-station-search"' in js
    assert 'id="mp-search"' not in js
    assert 'id="mp-go"' not in js
    assert 'Forecast PM2.5 here' in js


def test_station_suggestion_limit_allows_delhi_station_count():
    con = sqlite3.connect(ROOT / "migration/legacy_sqlite_backup.db")
    try:
        rows = con.execute("SELECT city, COUNT(*) FROM stations GROUP BY city").fetchall()
    finally:
        con.close()
    counts = dict(rows)
    assert counts["Hyderabad"] == 14
    assert counts["Delhi"] == 57
    assert counts["Mumbai"] == 25
    with patch("web_data.database", side_effect=RuntimeError("MySQL not running")):
        cities = web_data.location_suggestions("hyd")
    assert any(p["type"] == "city_reference" and "Hyderabad" in p["label"] for p in cities)


def test_legacy_ml_and_provenance_still_present():
    js = (ROOT / "web/app.js").read_text(encoding="utf-8")
    assert 'Modelled, not measured' in js
    assert 'Possible indicators, not confirmed causes' in js
    assert 'OUR XGBOOST' in js.upper()
    assert (ROOT / "ml_artifacts/xgboost_advanced.joblib").is_file()
    assert (ROOT / "migration/legacy_sqlite_backup.db").is_file()
