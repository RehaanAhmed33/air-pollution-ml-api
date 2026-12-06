from pathlib import Path
import tempfile
import pandas as pd
from cpcb_client import fetch_cpcb, save_snapshot, load_station_history, normalize, CPCBError, ist_now_naive

class Resp:
    status_code=200
    def __init__(self, val): self.val=val
    def json(self): return self.val

def test_two_page_fetch_and_normalize():
    now=ist_now_naive().strftime('%d-%m-%Y %H:%M:%S')
    calls=[]
    def fake(url, params, timeout):
        calls.append(params['offset'])
        if params['offset']==0:
            return Resp({'status':'ok','total':2,'records':[{'state':'Telangana','city':'Hyderabad','station':'A','latitude':'17.4','longitude':'78.4','pollutant_id':'PM2.5','pollutant_avg':'27','pollutant_unit':'ug/m3','last_update':now}]})
        return Resp({'status':'ok','total':2,'records':[{'state':'Telangana','city':'Hyderabad','station':'A','latitude':'17.4','longitude':'78.4','pollutant_id':'PM10','pollutant_avg':'42','pollutant_unit':'ug/m3','last_update':now}]})
    data, complete, pages=fetch_cpcb('test_key', city='Hyderabad', page_size=1, request_get=fake)
    assert complete and pages==2 and calls==[0,1]
    assert len(data)==2 and set(data['pollutant_id'])=={'PM2.5','PM10'}
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'log.csv'
        assert save_snapshot(data,p)==2
        assert save_snapshot(data,p)==2
        h=load_station_history(p,'Telangana','Hyderabad','A')
        assert len(h)==2

def test_invalid_key():
    try:
        fetch_cpcb('',city='Hyderabad')
    except CPCBError:
        return
    raise AssertionError('Missing key should fail')

if __name__=='__main__':
    test_two_page_fetch_and_normalize();test_invalid_key();print('Client tests passed')
