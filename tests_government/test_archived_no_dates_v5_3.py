"""V5.3: simplified archive UI must not hide data behind date filters."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_archive_ui_shows_one_pollutant_with_no_date_inputs():
    js = (ROOT / 'web' / 'app.js').read_text(encoding='utf8')
    section = js.split('async function renderHistorical(ctx) {', 1)[1].split('async function renderCompare(ctx)', 1)[0]
    assert 'id="hi-station"' in section
    assert 'id="hi-pollutant"' in section
    assert 'id="hi-csv"' in section
    assert 'id="hi-start"' not in section and 'id="hi-end"' not in section
    assert 'Archive from' not in section and 'Archive to' not in section
    assert "qs({ pollutant, granularity: 'raw' })" in section
    assert "qs({ station_id: station, pollutant })" in section
    assert 'hourly_modelled' in section
    assert 'no trend is invented' in section.lower()
