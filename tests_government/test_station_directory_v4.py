import json
import shutil
import sqlite3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_city_catalog_is_multi_city_and_hyderabad_count_is_grounded():
    con = sqlite3.connect(ROOT / 'migration' / 'legacy_sqlite_backup.db')
    try:
        rows = dict(con.execute("SELECT city,COUNT(*) FROM stations GROUP BY city").fetchall())
    finally:
        con.close()
    assert rows['Hyderabad'] == 14
    assert rows['Delhi'] == 57
    assert rows['Mumbai'] == 25


def test_frontend_station_logic_in_node():
    exe = shutil.which('node')
    if not exe:
        import pytest
        pytest.skip('Node.js unavailable')
    run = subprocess.run([exe, str(ROOT / 'tests_government' / 'test_station_directory_v4.js')],
                         capture_output=True, text=True, cwd=ROOT, timeout=20)
    assert run.returncode == 0, run.stdout + run.stderr


def test_location_map_files_linked_and_bundled():
    html = (ROOT / 'web' / 'index.html').read_text(encoding='utf-8')
    js = (ROOT / 'web' / 'app.js').read_text(encoding='utf-8')
    # Cache token changes with releases; test the station script is still linked.
    assert '/web/station_directory.js?v=' in html
    assert '/web/app.js?v=' in html
    assert 'Select a monitoring station' in js or 'Selected monitoring station' in js
    assert 'Forecast PM2.5 here' in js
    assert 'Archived records' in js
    assert 'Matching station directory' in js
    assert 'Source' in js or 'source' in js


def test_training_site_proximity_remains_enforced_in_backend():
    source = (ROOT / 'web_data.py').read_text(encoding='utf-8')
    assert "if coverage['outside_evaluated_coverage']:" in source
    assert '50 km coverage rule' in source
