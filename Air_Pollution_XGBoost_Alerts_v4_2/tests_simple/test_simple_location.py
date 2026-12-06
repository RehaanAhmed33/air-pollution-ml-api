import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import pandas as pd
from simple_location_service import (
    geocode_india, get_air_quality, parse_air_quality, unusual_hourly_changes,
    nearest_archived_station,
)

FIELDS = ['pm2_5','pm10','carbon_monoxide','nitrogen_dioxide','sulphur_dioxide','ozone','dust']


def payload():
    base = ['2026-11-29T11:00','2026-11-29T12:00','2026-11-29T13:00','2026-11-29T14:00']
    p = {
        'current': {'time':'2026-11-29T13:00', **{k:15 for k in FIELDS}},
        'current_units':{k:'μg/m³' for k in FIELDS},
        'hourly':{'time':base, **{k:[5,10,15,20] for k in FIELDS}},
        'hourly_units':{k:'μg/m³' for k in FIELDS},
    }
    return p


class FakeSession:
    def __init__(self, data, status=200):
        self.data = data
        self.response = Mock()
        self.response.json.return_value = data
        self.response.raise_for_status.return_value = None
        self.called = []
    def get(self, url, params, timeout):
        self.called.append((url,params,timeout))
        return self.response


class SimpleLocationTests(unittest.TestCase):
    def test_next_hour_is_external_model(self):
        got = parse_air_quality(payload())
        self.assertEqual(got['next_pm25'],20)
        self.assertEqual(got['next_hour'],'2026-11-29T14:00:00')
        self.assertEqual(got['values']['PM2.5'],15)
        self.assertEqual(got['source'],'Open-Meteo / CAMS modelled air quality')
        self.assertEqual(len(got['past']),3)

    def test_dont_include_future_as_history(self):
        got=parse_air_quality(payload())
        self.assertLessEqual(got['past']['time'].max(),pd.Timestamp('2026-11-29T13:00'))
        self.assertNotIn(20,got['past']['pm2_5'].tolist())

    def test_unknown_units_rejected(self):
        p=payload()
        p['current_units']['pm2_5']='AQI'
        p['hourly_units']['pm2_5']='AQI'
        got=parse_air_quality(p)
        self.assertIsNone(got['values']['PM2.5'])
        self.assertIsNone(got['next_pm25'])

    def test_co_mg_conversion(self):
        p=payload()
        p['current']['carbon_monoxide']=0.3
        p['current_units']['carbon_monoxide']='mg/m³'
        got=parse_air_quality(p)
        self.assertAlmostEqual(got['values']['CO'],300.0)

    def test_no_future_means_no_forecast(self):
        p=payload()
        for key in FIELDS:
            p['hourly'][key]=p['hourly'][key][:-1]
        p['hourly']['time']=p['hourly']['time'][:-1]
        self.assertIsNone(parse_air_quality(p)['next_pm25'])

    def test_missing_time_rejected(self):
        p=payload()
        del p['current']['time']
        with self.assertRaises(ValueError):
            parse_air_quality(p)

    def test_time_gap_does_not_create_one_hour_change(self):
        p=payload()
        p['hourly']['time'][1]='2026-11-29T10:00'
        got=parse_air_quality(p)
        self.assertTrue(pd.isna(got['past'].loc[got['past']['time']==pd.Timestamp('2026-11-29T13:00'),'change']).all())

    def test_change_heuristic_needs_eight_points(self):
        got=parse_air_quality(payload())
        changes, threshold=unusual_hourly_changes(got['past'])
        self.assertIsNone(threshold)
        self.assertEqual(len(changes),2)

    def test_modelled_hourly_request(self):
        provider=FakeSession(payload())
        res=get_air_quality(28.6,77.2,session=provider)
        self.assertEqual(res['values']['PM2.5'],15)
        self.assertEqual(provider.called[0][1]['timezone'],'Asia/Kolkata')
        self.assertIn('hourly',provider.called[0][1])
        self.assertEqual(provider.called[0][1]['forecast_days'],2)

    def test_reject_out_of_range_coordinates(self):
        with self.assertRaises(ValueError):
            get_air_quality(200,77)

    def test_geocode_india_only(self):
        fake=FakeSession({'results':[
            {'name':'Delhi','admin1':'Delhi','country':'India','country_code':'IN','latitude':28.6,'longitude':77.2},
            {'name':'Delhi','country':'Elsewhere','country_code':'XX','latitude':45.0,'longitude':-99.1}]})
        got=geocode_india('Delhi',session=fake)
        self.assertEqual(len(got),1)
        self.assertEqual(got[0]['latitude'],28.6)
        self.assertEqual(fake.called[0][1]['countryCode'],'IN')

    def test_missing_db_is_optional(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(nearest_archived_station(28.6,77.2,Path(tmp)/'missing.db'))

    def test_nearest_saved_station_not_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/'db.sqlite'
            with sqlite3.connect(db) as con:
                con.executescript('''
                  CREATE TABLE stations(id INTEGER PRIMARY KEY,name TEXT,city TEXT,state TEXT,latitude REAL,longitude REAL);
                  CREATE TABLE snapshots(id INTEGER PRIMARY KEY,imported_at TEXT);
                  CREATE TABLE readings(station_id INTEGER,snapshot_id INTEGER,pollutant TEXT,raw_avg TEXT,source_time TEXT);
                  INSERT INTO stations VALUES(1,'Example station','Delhi','Delhi',28.6139,77.209);
                  INSERT INTO snapshots VALUES(1,'2026-11-26');
                  INSERT INTO readings VALUES(1,1,'PM2.5','44','2026-11-26 12:00:00');
                ''')
            res=nearest_archived_station(28.6139,77.209,db)
            self.assertEqual(res['station'],'Example station')
            self.assertEqual(res['readings'].iloc[0]['raw_avg'],'44')
            self.assertIsNone(nearest_archived_station(17.385,78.49,db))

if __name__=='__main__':
    unittest.main()
