import unittest
from tempfile import TemporaryDirectory
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd

from live_xgboost_service import (
    prepare_experimental_features, InputUnavailable, estimate_missing_value,
    _history_from_model, predict_xgboost, WEATHER_KEYS, WEATHER_UNITS,
)
from feature_builder import FEATURES


def fixtures():
    t=datetime(2026,11,30,10,0)
    times=[(t-timedelta(hours=i)).isoformat(timespec='minutes') for i in range(220,-25,-1)]
    keys=['pm2_5','pm10','carbon_monoxide','nitrogen_dioxide','sulphur_dioxide','ozone','dust']
    values=[float(35+(i%17)) for i in range(len(times))]
    hourly={'time':times,'pm2_5':values,'pm10':[50.]*len(times),
            'carbon_monoxide':[250.]*len(times),'nitrogen_dioxide':[12.]*len(times),
            'sulphur_dioxide':[4.]*len(times),'ozone':[42.]*len(times),
            'dust':[3.]*len(times)}
    air={'current':{'time':t.isoformat(timespec='minutes')},'hourly':hourly,
         'hourly_units':{k:'µg/m³' for k in keys}}
    weather_hourly={'time':times}
    weather_units={}
    wvals={'temperature_2m':25.,'relative_humidity_2m':65.,'wind_speed_10m':6.,
           'wind_direction_10m':140.,'precipitation':0.,'pressure_msl':1011.}
    wunits={'temperature_2m':'°C','relative_humidity_2m':'%',
            'wind_speed_10m':'km/h','wind_direction_10m':'°',
            'precipitation':'mm','pressure_msl':'hPa'}
    for k,v in wvals.items():weather_hourly[k]=[v]*len(times)
    return air, {'hourly':weather_hourly,'hourly_units':wunits}

class FakeResponse:
    def __init__(self,data):self.data=data
    def raise_for_status(self):pass
    def json(self):return self.data
class FakeSession:
    def __init__(self):self.calls=[]
    def get(self,url,timeout):
        self.calls.append(url)
        return FakeResponse({'required_features':FEATURES})
    def post(self,url,json,timeout):
        self.calls.append(url)
        assert list(json['features'])==FEATURES
        return FakeResponse({'predicted_pm25_ugm3':54.3})

class ExperimentalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference=pd.read_csv(Path(__file__).parents[1]/'historical_input_reference.csv.gz')

    def test_uses_modelled_hourly_series_and_imputes_dust(self):
        air,weather=fixtures()
        out=prepare_experimental_features(28.6139,77.209,air,weather,self.reference)
        self.assertEqual(len(out['features']),32)
        self.assertEqual(list(out['features']),FEATURES)
        self.assertEqual(out['interpolated_pm25_history_hours'],0)
        self.assertIn('Dust_ugm3',out['estimated_fields'])
        self.assertTrue(out['provenance']['Dust_ugm3'].startswith('ESTIMATED'))
        self.assertEqual((pd.Timestamp(out['target_time_ist'])-pd.Timestamp(out['anchor_time_ist'])),pd.Timedelta(hours=1))

    def test_no_future_hourly_data_used(self):
        air,weather=fixtures()
        a=prepare_experimental_features(28.6139,77.209,air,weather,self.reference)
        idx=air['hourly']['time'].index('2026-11-30T11:00')
        for key in ('pm2_5','pm10','carbon_monoxide','nitrogen_dioxide','ozone','sulphur_dioxide'):
            air['hourly'][key][idx]=9999.
        b=prepare_experimental_features(28.6139,77.209,air,weather,self.reference)
        self.assertEqual(a['features'],b['features'])

    def test_missing_current_pm25_refused(self):
        air,weather=fixtures()
        at=air['hourly']['time'].index('2026-11-30T10:00')
        air['hourly']['pm2_5'][at]=None
        with self.assertRaisesRegex(InputUnavailable,'Current modelled PM2.5'):
            prepare_experimental_features(28.6139,77.209,air,weather,self.reference)

    def test_one_short_gap_interpolated_with_provenance(self):
        air,weather=fixtures()
        at=air['hourly']['time'].index('2026-11-29T10:00')
        air['hourly']['pm2_5'][at]=None
        out=prepare_experimental_features(28.6139,77.209,air,weather,self.reference)
        self.assertEqual(out['interpolated_pm25_history_hours'],1)

    def test_many_missing_history_rejected(self):
        air,weather=fixtures()
        for i,x in enumerate(air['hourly']['time']):
            if '2026-11-27' in x or '2026-11-28' in x:air['hourly']['pm2_5'][i]=None
        with self.assertRaisesRegex(InputUnavailable,'missing hours'):
            prepare_experimental_features(28.6139,77.209,air,weather,self.reference)

    def test_wrong_units_estimated_only_if_historical_reference_available(self):
        air,weather=fixtures()
        air['hourly_units']['carbon_monoxide']='ppm'
        out=prepare_experimental_features(28.6139,77.209,air,weather,self.reference)
        self.assertIn('CO_ugm3',out['estimated_fields'])
        self.assertIn('CO_ugm3',out['features'])

    def test_api_actual_response_is_our_model_not_provider_forecast(self):
        session=FakeSession()
        values={name:1. for name in FEATURES}
        # Verify remote fallback in a folder WITHOUT a local saved bundle.
        # The shipped project intentionally uses its bundled model by default.
        with TemporaryDirectory() as empty_dir:
            response=predict_xgboost(values,root=Path(empty_dir),session=session,api_url='https://example.test')
        self.assertEqual(response['predicted_pm25_ugm3'],54.3)
        self.assertEqual(response['execution'],'deployed project XGBoost API')
        self.assertEqual(len(session.calls),2)

    def test_schema_mismatch_is_rejected(self):
        session=FakeSession()
        with self.assertRaisesRegex(InputUnavailable,'schema mismatch'):
            predict_xgboost({'PM2_5_ugm3':32.},root=Path(__file__).parents[1],session=session)

    def test_missing_reference_rejected(self):
        air,weather=fixtures()
        with self.assertRaisesRegex(InputUnavailable,'historical reference'):
            prepare_experimental_features(28.6139,77.209,air,weather,reference=pd.DataFrame())

if __name__=='__main__':unittest.main()
