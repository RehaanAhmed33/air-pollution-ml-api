"""Tests for read-only MySQL overview, filtering and modelled trend provenance."""
import unittest
from unittest.mock import patch, Mock
import pandas as pd
from overview_service import filter_directory, map_points, overview_stats, station_readings
from simple_location_service import parse_air_quality, get_air_quality


def stations():
    return pd.DataFrame([
        {'id':1,'station':'Begumpet','city':'Hyderabad','state':'Telangana','latitude':17.45,'longitude':78.46,'archived_readings':7},
        {'id':2,'station':'Other','city':'Hyderabad','state':'Telangana','latitude':None,'longitude':None,'archived_readings':2},
        {'id':3,'station':'Central Delhi','city':'Delhi','state':'Delhi','latitude':28.61,'longitude':77.2,'archived_readings':8},
        {'id':4,'station':'Invalid','city':'Delhi','state':'Delhi','latitude':91,'longitude':77.0,'archived_readings':4},
    ])


class TestOverview(unittest.TestCase):
    def test_station_city_filter(self):
        r=filter_directory(stations(),state='Telangana',city='Hyderabad')
        self.assertEqual(r['station'].tolist(),['Begumpet','Other'])

    def test_literal_nonregex_search(self):
        r=filter_directory(stations(),search='.*')
        self.assertTrue(r.empty)
        r=filter_directory(stations(),search='BeGuM')
        self.assertEqual(r.iloc[0]['id'],1)

    def test_coordinate_filter(self):
        r=filter_directory(stations(),only_mappable=True)
        self.assertEqual(r['id'].tolist(),[1,3])

    def test_map_rejects_missing_or_invalid_points(self):
        self.assertEqual(len(map_points(stations())),2)

    def test_no_db_mutation_in_overview(self):
        import inspect
        import overview_service
        text=inspect.getsource(overview_service)
        self.assertNotIn('UPDATE stations',text)
        self.assertNotIn('DELETE FROM readings',text)

    def test_station_readings_uses_bound_id(self):
        with patch('overview_service.fetch_df',return_value=pd.DataFrame()) as f:
            station_readings(Mock(),101)
            sql, params=f.call_args.args[1:]
            self.assertIn('WHERE r.station_id=%s',sql)
            self.assertEqual(params,(101,))
        with self.assertRaises(ValueError):
            station_readings(None,0)

    def test_statistics_and_snapshot_data(self):
        def count(con,name): return {'snapshots':1,'stations':570,'readings':3990,'research_notes':0}[name]
        with patch('overview_service.count_table',side_effect=count), patch('overview_service.fetch_all',side_effect=[
            [{'states':25,'cities':125,'geo_stations':520}],
            [{'oldest_source_time':None,'latest_source_time':'2026-11-26 12:00:00'}],
            [{'filename':'archive.csv','imported_at':'2026-11-30T03:00:00+00:00','row_count':3990}]]):
            s=overview_stats(Mock())
        self.assertEqual(s['readings'],3990)
        self.assertEqual(s['geo_stations'],520)
        self.assertEqual(s['last_import']['filename'],'archive.csv')

    def test_history_never_contains_future_modelled_forecast(self):
        fields=['pm2_5','pm10','carbon_monoxide','nitrogen_dioxide','sulphur_dioxide','ozone','dust']
        times=['2026-12-01T10:00','2026-12-01T11:00','2026-12-01T12:00']
        vals={'current': {'time':'2026-12-01T11:00',**{field:12 for field in fields}},
             'current_units': {field:'µg/m³' for field in fields},
             'hourly': {'time':times,**{field:[10,12,14] for field in fields}},
             'hourly_units':{field:'µg/m³' for field in fields}}
        r=parse_air_quality(vals)
        self.assertEqual(len(r['hourly_history']),2)
        self.assertTrue((r['hourly_history']['time']<=pd.Timestamp('2026-12-01T11:00')).all())
        self.assertEqual(len(r['hourly_history'].columns),8)

    def test_incompatible_history_units_blank_not_fabricated(self):
        fields=['pm2_5','pm10','carbon_monoxide','nitrogen_dioxide','sulphur_dioxide','ozone','dust']
        vals={'current':{'time':'2026-12-01T11:00',**{f:12 for f in fields}},
              'current_units':{f:'AQI' for f in fields},
              'hourly':{'time':['2026-12-01T11:00'],**{f:[12] for f in fields}},
              'hourly_units':{f:'AQI' for f in fields}}
        r=parse_air_quality(vals)
        self.assertTrue(r['hourly_history']['pm2_5'].isna().all())

    def test_api_retrieval_timestamp_is_real_utc_metadata(self):
        fields=['pm2_5','pm10','carbon_monoxide','nitrogen_dioxide','sulphur_dioxide','ozone','dust']
        vals={'current':{'time':'2026-12-01T11:00',**{f:12 for f in fields}},
              'current_units':{f:'µg/m³' for f in fields},
              'hourly':{'time':['2026-12-01T11:00'],**{f:[12] for f in fields}},
              'hourly_units':{f:'µg/m³' for f in fields}}
        response=Mock(); response.json.return_value=vals
        session=Mock(); session.get.return_value=response
        r=get_air_quality(17.45,78.46,session=session)
        self.assertIn('+00:00',r['retrieved_at_utc'])

if __name__=='__main__':
    unittest.main()
