import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from feature_builder import FEATURES,build_features
from station_services import fetch_weather,distance_km,nearest_training_location
from evaluate_saved_results import validate_predictions,metrics


def fixture():
    t=datetime(2026,11,26,17)
    observation={x:float(5+i) for i,x in enumerate(FEATURES[:15])}
    observation.update({'Latitude':17.385,'Longitude':78.4867,
                        'Humidity_Percent':55,'Wind_Dir_10m':90,
                        'PM2_5_ugm3':65,'Precipitation_mm':0,
                        'Datetime':t})
    history=[{'Datetime':t-timedelta(hours=168-i),'PM2_5_ugm3':float(i+1)} for i in range(168)]
    return observation,history

class TestFeatures(unittest.TestCase):
    def test_feature_count_order_and_math(self):
        obs,hist=fixture()
        reverse=list(reversed(FEATURES))
        out=build_features(obs,hist,reverse)
        self.assertEqual(list(out),reverse)
        self.assertEqual(out['pm25_lag_168'],1)
        self.assertEqual(out['pm25_lag_1'],168)
        self.assertAlmostEqual(out['pm25_mean_6'],np.mean([164,165,166,167,168,65]))
        self.assertAlmostEqual(out['hour_sin'],np.sin(2*np.pi*17/24))
    def test_missing_history_is_refused(self):
        obs,hist=fixture()
        with self.assertRaisesRegex(ValueError,'168'):build_features(obs,hist[:24],FEATURES)
    def test_history_gap_is_refused(self):
        obs,hist=fixture();hist[12]['Datetime']+=timedelta(hours=1)
        with self.assertRaisesRegex(ValueError,'timestamp mismatch'):build_features(obs,hist,FEATURES)
    def test_schema_name_mismatch_is_refused(self):
        obs,hist=fixture();names=FEATURES.copy();names[-1]='wrong_feature'
        with self.assertRaisesRegex(ValueError,'schema mismatch'):build_features(obs,hist,names)
    def test_future_data_refused(self):
        obs,hist=fixture();hist[-1]['Datetime']=obs['Datetime']+timedelta(hours=1)
        with self.assertRaisesRegex(ValueError,'timestamp mismatch'):build_features(obs,hist,FEATURES)

class TestWeather(unittest.TestCase):
    def test_haversine(self):
        self.assertAlmostEqual(distance_km(17.385,78.4867,17.385,78.4867),0)
    @patch('station_services.requests.get')
    def test_api_mock_weather_success(self,get):
        raw={'temperature_2m':29,'relative_humidity_2m':61,'wind_speed_10m':8,
             'wind_direction_10m':90,'precipitation':0,'pressure_msl':1006}
        units={'temperature_2m':'°C','relative_humidity_2m':'%',
               'wind_speed_10m':'km/h','wind_direction_10m':'°',
               'precipitation':'mm','pressure_msl':'hPa'}
        get.return_value.json.return_value={'current':{'time':'2026-11-26T18:00',**raw},'current_units':units}
        get.return_value.raise_for_status.return_value=None
        result=fetch_weather(17.385,78.4867)
        self.assertEqual(result['values']['Wind_Speed_10m_kmh'],8)
    @patch('station_services.requests.get')
    def test_missing_weather_rejected(self,get):
        get.return_value.json.return_value={'current':{'time':'2026-11-26T18:00'},'current_units':{}}
        with self.assertRaisesRegex(ValueError,'missing required variable'):fetch_weather(17.385,78.4867)
    @patch('station_services.requests.get')
    def test_weather_timeout(self,get):
        import requests
        get.side_effect=requests.exceptions.ReadTimeout('upstream failed')
        with self.assertRaisesRegex(RuntimeError,'weather request failed'):fetch_weather(17.385,78.4867)

class TestEvaluation(unittest.TestCase):
    def test_metrics(self):
        m=metrics([10,20,30],[10,20,30]);self.assertEqual(m['MAE'],0);self.assertEqual(m['R2'],1)
    def test_future_label_leakage_check(self):
        d=pd.DataFrame([{'site':'X','Latitude':17,'Longitude':78,'Datetime':'2025-06-01 10:00:00',
                         'target_time':'2025-06-01 09:00:00','actual':10,'predicted':10}])
        with self.assertRaisesRegex(ValueError,'one hour'):validate_predictions(d)
    def test_seasonal_is_target_minus_24_hours(self):
        from evaluate_saved_results import run
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d);t=datetime(2025,6,1,10)
            source=pd.DataFrame([{'Latitude':17.385,'Longitude':78.4867,
                                  'Datetime':t-timedelta(hours=25-i),'PM2_5_ugm3':float(i+1)}
                                for i in range(26)])
            source.to_csv(folder/'validated_dataset.csv',index=False)
            pred=pd.DataFrame([{'site':'a','Latitude':17.385,'Longitude':78.4867,
                                'Datetime':t,'target_time':t+timedelta(hours=1),
                                'actual':26.,'predicted':25.,'persistence_pred':26.}])
            pred.to_csv(folder/'test_predictions_final.csv',index=False)
            run(folder)
            out=pd.read_csv(folder/'validation_v2/test_predictions_with_baselines.csv')
            # target_time=t+1; target_time-24=t-23 which is the 3rd source row.
            self.assertEqual(out['seasonal_pred'].iloc[0],3.)

if __name__=='__main__':unittest.main()

class TestAPIWithMockedModel(unittest.TestCase):
    """API tests do not need the real, private or uploaded Joblib model."""
    @classmethod
    def setUpClass(cls):
        import importlib.util,joblib
        class FakeImputer:
            def transform(self,df):return df.to_numpy(dtype=float)
        class FakeModel:
            def predict(self,X):return np.array([np.log1p(55.0)])
        path=ROOT/'api'/'main.py'
        sys.path.insert(0,str(ROOT/'api'))
        spec=importlib.util.spec_from_file_location('air_project_api_mock',path)
        module=importlib.util.module_from_spec(spec)
        with patch.object(joblib,'load',return_value={'model':FakeModel(),'imputer':FakeImputer(),'features':FEATURES}):
            spec.loader.exec_module(module)
        cls.api=module
    def _payload(self):
        t=datetime(2026,11,26,17)
        poll={}
        for f in self.api.POLLUTANTS:
            poll[f]={'value':65 if f=='PM2_5_ugm3' else 35,
                     'unit':'ug/m3','observed_at':t,'averaging_period':'1h'}
        poll['CO_ugm3']['value']=0.65
        poll['CO_ugm3']['unit']='mg/m3'
        history=[{'Datetime':t-timedelta(hours=168-i),'PM2_5_ugm3':65.} for i in range(168)]
        return self.api.LocationForecastRequest(user_latitude=17.385,user_longitude=78.4867,
                    station_latitude=17.385,station_longitude=78.4867,
                    station_id='verified-station-test',station_provider='mock authority',
                    observation_time_ist=t,station_pollutants=poll,pm25_history=history)
    def test_api_location_refuses_missing_pollutant(self):
        from fastapi import HTTPException
        p=self._payload();p.station_pollutants.pop('Dust_ugm3')
        with patch.object(self.api,'nearest_training_location',return_value={'within_50km':True}):
            with self.assertRaises(HTTPException) as cm:self.api.predict_location(p)
        self.assertEqual(cm.exception.status_code,422)
    def test_api_location_refuses_outside_coverage(self):
        from fastapi import HTTPException
        p=self._payload()
        with patch.object(self.api,'nearest_training_location',return_value={'within_50km':False}):
            with self.assertRaises(HTTPException) as cm:self.api.predict_location(p)
        self.assertEqual(cm.exception.status_code,422)
    def test_api_success_with_mocked_weather_and_model(self):
        p=self._payload()
        w={'values':{'Temp_2m_C':30.,'Humidity_Percent':55.,
                     'Wind_Speed_10m_kmh':8.,'Wind_Dir_10m':90.,
                     'Precipitation_mm':0.,'Pressure_MSL_hPa':1012.},
           'time_ist':'2026-11-26T17:00'}
        with patch.object(self.api,'nearest_training_location',return_value={'within_50km':True}) as _, \
             patch.object(self.api,'fetch_weather',return_value=w):
            result=self.api.predict_location(p)
        self.assertEqual(result['predicted_pm25_ugm3'],55.)
        self.assertEqual(result['history_count'],168)
        self.assertEqual(result['forecast_time_ist'],'2026-11-26T18:00:00')
