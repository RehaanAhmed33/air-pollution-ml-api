"""Citizen categories need a complete 24h modelled history, never one-hour readings."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import pytest
import web_service as svc
from fakes import FakeProviders


def test_exact_24_hours_and_mean():
    air=FakeProviders().air_now(28.6139,77.209)
    result=svc.pm25_24h_summary(air)
    assert result['available'] is True
    assert result['valid_hours']==24
    manual=float(air['hourly_history'].tail(24)['pm2_5'].mean())
    assert result['average']==round(manual,2)

def test_one_future_hour_does_not_change_category():
    air=FakeProviders().air_now(28.6139,77.209)
    a=svc.pm25_24h_summary(air)
    extra=pd.DataFrame([{'time':pd.Timestamp(air['current_time'])+pd.Timedelta(hours=1),'pm2_5':20000.0}])
    air['hourly_history']=pd.concat([air['hourly_history'],extra],ignore_index=True)
    b=svc.pm25_24h_summary(air)
    assert a==b

def test_no_category_when_hour_missing():
    air=FakeProviders().air_now(28.6139,77.209)
    air['hourly_history']=air['hourly_history'].drop(air['hourly_history'].index[-10])
    result=svc.pm25_24h_summary(air)
    assert not result['available'] and result['valid_hours']==23

def test_no_category_when_bad_units_or_nan():
    air=FakeProviders().air_now(28.6139,77.209)
    air['hourly_history'].loc[air['hourly_history'].index[-1],'pm2_5']=float('nan')
    assert svc.pm25_24h_summary(air)['available'] is False

def test_bad_history_never_falls_back_to_current_or_xgb():
    class BrokenHistory(FakeProviders):
        def air_now(self,lat,lon):
            air=super().air_now(lat,lon)
            air['hourly_history']=pd.DataFrame({'time':[], 'pm2_5':[]})
            return air
    d=svc.citizen_verdict(BrokenHistory(),28.6139,77.209)
    assert d['verdict']=='unavailable'
    assert d['averaging']['valid_hours']==0
    assert d['forecast']['available'] is True
    assert d['band'] is None

def test_current_pm25_does_not_determine_24h_classification():
    class CurrentSpike(FakeProviders):
        def air_now(self,lat,lon):
            air=super().air_now(lat,lon)
            air['values']['PM2.5']=9999.0
            return air
    base=svc.citizen_verdict(FakeProviders(),13.0827,80.2707)
    spiked=svc.citizen_verdict(CurrentSpike(),13.0827,80.2707)
    assert spiked['verdict']==base['verdict']
    assert spiked['pm25']==base['pm25']
    assert spiked['current_pm25']==9999.0

def test_24h_threshold_boundary():
    assert svc.pm25_verdict(60.0)['verdict']=='not_polluted'
    assert svc.pm25_verdict(60.01)['verdict']=='polluted'
