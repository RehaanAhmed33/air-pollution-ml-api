"""Masked historical-value validation for proposed missing-input estimates.

These historical rows are NOT field validation for Open-Meteo-modelled inputs.
"""
from pathlib import Path
import numpy as np
import pandas as pd
from live_xgboost_service import estimate_missing_value

root=Path(__file__).resolve().parent
ref=pd.read_csv(root/'historical_input_reference.csv.gz')
indices=np.random.default_rng(2026).permutation(len(ref))
test=ref.iloc[indices[:120]]
donors=ref.iloc[indices[120:]]
targets=['Dust_ugm3','PM10_ugm3','CO_ugm3','NO2_ugm3','SO2_ugm3','O3_ugm3','Humidity_Percent','Temp_2m_C']
records=[]
for target in targets:
    errs=[];base=[]
    baseline=float(donors[target].median())
    for row in test.itertuples(index=False):
        d=row._asdict()
        known={k:v for k,v in d.items() if k!=target}
        anchor=pd.Timestamp(year=2024,month=int(d['month']),day=15,hour=int(d['hour']))
        pred,_=estimate_missing_value(target,known,d['Latitude'],d['Longitude'],anchor,donors)
        y=float(d[target]);errs.append(abs(pred-y));base.append(abs(baseline-y))
    row={'variable':target,'n_holdout':len(errs),'knn_mae':float(np.mean(errs)),'median_mae':float(np.mean(base)),
         'preferred':'historical analogues' if np.mean(errs)<np.mean(base) else 'global historical median'}
    records.append(row)
    print(row)
out=pd.DataFrame(records)
out.to_csv(root/'imputation_validation.csv',index=False)
