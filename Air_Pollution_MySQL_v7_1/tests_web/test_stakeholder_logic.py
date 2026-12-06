import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
import stakeholder_logic as sl


def test_pm25_band_edges():
    assert sl.band('PM2.5', 30)['label'] == 'Good'
    assert sl.band('PM2.5', 30.1)['label'] == 'Satisfactory'
    assert sl.band('PM2.5', 60)['label'] == 'Satisfactory'
    assert sl.band('PM2.5', 60.1)['label'] == 'Moderate'
    assert sl.band('PM2.5', 251)['label'] == 'Severe'


def test_co_is_compared_in_mg_per_m3():
    assert sl.band('CO', 900)['level'] == 0       # 0.9 mg/m3
    assert sl.band('CO', 2500)['level'] == 2      # 2.5 mg/m3


def test_band_rejects_bad_input():
    assert sl.band('PM2.5', None) is None
    assert sl.band('PM2.5', float('nan')) is None
    assert sl.band('PM2.5', -1) is None
    assert sl.band('Dust', 50) is None            # no official band


def test_verdict_threshold():
    assert sl.pm25_verdict(60)['verdict'] == 'not_polluted'
    assert sl.pm25_verdict(60.5)['verdict'] == 'polluted'
    with pytest.raises(ValueError):
        sl.pm25_verdict(None)


def test_india_box():
    assert sl.inside_india_box(28.6, 77.2)
    assert not sl.inside_india_box(51.5, -0.1)
    assert not sl.inside_india_box('x', 77)


def test_priority_areas_are_complete_and_unique():
    ids = [a['id'] for a in sl.PRIORITY_AREAS]
    assert len(ids) == len(set(ids)) >= 10
    assert all(sl.inside_india_box(a['lat'], a['lon']) for a in sl.PRIORITY_AREAS)


def test_priority_areas_match_training_sites():
    import csv
    root = Path(__file__).resolve().parents[1]
    sites = {(round(float(r['Latitude']), 3), round(float(r['Longitude']), 3))
             for r in csv.DictReader(open(root / 'api' / 'training_site_coordinates.csv'))}
    for a in sl.PRIORITY_AREAS:
        assert (round(a['lat'], 3), round(a['lon'], 3)) in sites, a['name']


def ids(items):
    return [i['id'] for i in items]


def test_traffic_indicator_needs_no2_and_co():
    got = sl.possible_indicators({'PM2.5': 40, 'PM10': 60, 'NO₂': 120, 'CO': 3500, 'SO₂': 5, 'O₃': 30, 'Dust': 1})
    assert 'traffic' in ids(got)
    assert got[0]['strength'] in ('strong', 'moderate')
    assert all('does not confirm' in i['caveat'] for i in got)


def test_dust_indicator_from_pm_ratio():
    got = sl.possible_indicators({'PM2.5': 80, 'PM10': 260, 'NO₂': 10, 'CO': 300, 'SO₂': 5, 'O₃': 30, 'Dust': 5})
    assert 'dust' in ids(got) and 'fine' not in ids(got)


def test_fine_particles_and_stagnation():
    vals = {'PM2.5': 150, 'PM10': 190, 'NO₂': 10, 'CO': 300, 'SO₂': 5, 'O₃': 30, 'Dust': 5}
    got = sl.possible_indicators(vals, {'wind_speed_kmh': 2.0})
    assert {'fine', 'stagnation'} <= set(ids(got))
    assert 'stagnation' not in ids(sl.possible_indicators(vals, {'wind_speed_kmh': 15}))


def test_industry_and_ozone():
    got = sl.possible_indicators({'PM2.5': 20, 'PM10': 30, 'NO₂': 10, 'CO': 300, 'SO₂': 120, 'O₃': 150, 'Dust': 1})
    assert 'industry' in ids(got)
    assert 'ozone' not in ids(got)  # no evidence of strong sun
    got_sun = sl.possible_indicators({'PM2.5': 20, 'PM10': 30, 'NO₂': 10, 'CO': 300, 'SO₂': 120, 'O₃': 150, 'Dust': 1}, {'shortwave_radiation_wm2': 480})
    assert {'industry', 'ozone'} <= set(ids(got_sun))


def test_clean_air_gives_no_invented_cause():
    got = sl.possible_indicators({'PM2.5': 12, 'PM10': 20, 'NO₂': 10, 'CO': 300, 'SO₂': 5, 'O₃': 30, 'Dust': 1})
    assert ids(got) == ['none']


def test_missing_values_do_not_crash():
    assert ids(sl.possible_indicators({})) == ['none']


def test_rain_note_added():
    got = sl.possible_indicators({'PM2.5': 150, 'PM10': 190}, {'wind_speed_kmh': 2, 'precipitation_mm': 1.2})
    assert any('Rain' in e for e in got[0]['evidence'])


def test_ranking_puts_missing_last():
    rows = [{'pm25': 40}, {'pm25': None}, {'pm25': 90}]
    assert [r['pm25'] for r in sl.rank_by_pm25(rows)] == [90, 40, None]


def test_single_hour_indicators_not_cpcb_categories():
    got=sl.possible_indicators({'PM2.5': 190, 'PM10': 230, 'NO₂': 120, 'CO': 2500, 'SO₂': 95, 'O₃': 140, 'Dust': 5}, {'wind_speed_kmh': 2})
    assert 'traffic' in ids(got)
    assert all('CPCB category' not in ' '.join(i['evidence']) for i in got)
    assert all('project screening rules' in i['caveat'] or 'project screening' in i['caveat'] for i in got)
