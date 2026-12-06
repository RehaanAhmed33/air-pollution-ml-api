"""Evaluate saved next-hour predictions using exact site/time alignment.
No models are trained or overwritten. Usage:
python evaluate_saved_results.py --results "C:\\Users\\TECH-GENIUSES\\final_project_results"
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd

CORE = ["Latitude", "Longitude", "Datetime", "PM2_5_ugm3"]


def parse_times(series: pd.Series) -> pd.Series:
    t = series.astype('string').str.strip().str.replace(r'\.(?=\d{1,2}$)', ':', regex=True)
    parsed = pd.to_datetime(t, format='%d-%m-%Y %H:%M', errors='coerce')
    for fmt in ('%Y-%m-%d %H:%M:%S','%Y-%m-%d %H:%M','%Y-%m-%dT%H:%M:%S'):
        parsed = parsed.fillna(pd.to_datetime(t, format=fmt, errors='coerce'))
    return parsed


def metrics(y, pred):
    a = np.asarray(y, dtype=float)
    p = np.asarray(pred, dtype=float)
    ok = np.isfinite(a) & np.isfinite(p)
    a,p = a[ok],p[ok]
    if not len(a):
        return {"n":0,"MAE":None,"RMSE":None,"R2":None}
    error = a-p
    sst = np.square(a-a.mean()).sum()
    return {"n":int(len(a)),"MAE":round(float(np.abs(error).mean()),5),
            "RMSE":round(float(np.sqrt(np.square(error).mean())),5),
            "R2":round(float(1-np.square(error).sum()/sst),5) if sst>0 else None}


def load_source(raw_path: Path):
    raw = pd.read_csv(raw_path, usecols=CORE, low_memory=False)
    raw['Datetime'] = parse_times(raw['Datetime'])
    for key in ('Latitude','Longitude'):
        raw[key] = pd.to_numeric(raw[key], errors='coerce').round(4)
    raw['PM2_5_ugm3'] = pd.to_numeric(raw['PM2_5_ugm3'], errors='coerce')
    raw = raw.dropna(subset=CORE)
    duplicates = int(raw.duplicated(['Latitude','Longitude','Datetime']).sum())
    # Don't pretend ambiguous timestamps have unique measured values.
    raw = raw.drop_duplicates(['Latitude','Longitude','Datetime'],keep=False)
    return raw, duplicates


def choose_predictions(folder: Path, optional_file=None):
    if optional_file is not None:
        p=Path(optional_file)
        if not p.is_file(): raise FileNotFoundError(p)
        return p, 'User-selected saved model (identity not independently verified)'
    for name,label in [
        ('test_predictions_final.csv','Saved final model (reported Random Forest)'),
        ('test_predictions.csv','Legacy saved model — not verified as final Random Forest'),
    ]:
        p=folder/name
        if p.is_file():return p,label
    raise FileNotFoundError('Missing test_predictions_final.csv (or test_predictions.csv fallback)')


def validate_predictions(df):
    req = {'site','target_time','actual','predicted','Latitude','Longitude'}
    if not req.issubset(df): raise ValueError('Missing prediction columns: '+repr(sorted(req-set(df))))
    df=df.copy()
    df['site']=df['site'].astype(str)
    df['target_time']=parse_times(df['target_time'])
    if 'Datetime' in df: df['Datetime']=parse_times(df['Datetime'])
    for c in ('Latitude','Longitude','actual','predicted','persistence_pred'):
        if c in df: df[c]=pd.to_numeric(df[c],errors='coerce')
    for c in ('Latitude','Longitude'):df[c]=df[c].round(4)
    if df['target_time'].isna().any():raise ValueError('Unparseable target timestamps')
    if df.duplicated(['site','target_time']).any():raise ValueError('Duplicate site + target_time forecast records')
    if 'Datetime' in df:
        mismatch = (df['target_time']-df['Datetime'])!=pd.Timedelta(hours=1)
        if mismatch.any():raise ValueError(f'{int(mismatch.sum())} target rows are not one hour ahead')
    return df


def run(results: Path, raw_file=None, prediction_file=None):
    results=Path(results)
    prediction_path,label=choose_predictions(results,prediction_file)
    df=validate_predictions(pd.read_csv(prediction_path,low_memory=False))
    paths=([Path(raw_file)] if raw_file else
            [results/'validated_dataset.csv',results/'AIR_cleaned_16_columns.csv',
             results.parent/'AIR_cleaned_16_columns.csv', results/'AIR.csv',
             results.parent/'AIR.csv'])
    src_path=next((p for p in paths if p.is_file()),None)
    if src_path is None:raise FileNotFoundError('Need validated_dataset.csv, AIR_cleaned_16_columns.csv or AIR.csv for seasonal baseline')
    raw,duplicate_history=load_source(src_path)
    # Only earlier records can be used for 24-hour seasonal naive.
    right=raw.rename(columns={'Datetime':'seasonal_time','PM2_5_ugm3':'seasonal_pred'})
    df['seasonal_time']=df['target_time']-pd.Timedelta(hours=24)
    df=df.merge(right,on=['Latitude','Longitude','seasonal_time'],how='left',validate='many_to_one')
    if 'persistence_pred' not in df:
        if 'Datetime' not in df:
            raise ValueError('No persistence_pred and no input Datetime to reconstruct it safely')
        current=raw.rename(columns={'Datetime':'input_time','PM2_5_ugm3':'persistence_pred'})
        df['input_time']=df['Datetime']
        df=df.merge(current,on=['Latitude','Longitude','input_time'],how='left',validate='many_to_one')

    xgb_path=results/'xgboost_test_predictions.csv'
    if xgb_path.is_file():
        xgb=pd.read_csv(xgb_path,usecols=['site','target_time','xgb_predicted'])
        xgb['site']=xgb['site'].astype(str)
        xgb['target_time']=parse_times(xgb['target_time'])
        if xgb.duplicated(['site','target_time']).any():raise ValueError('Duplicate XGB test targets')
        df=df.merge(xgb,on=['site','target_time'],how='left',validate='one_to_one')

    choices={'Saved model': 'predicted', 'Persistence':'persistence_pred',
             'Seasonal naive (24h)':'seasonal_pred'}
    if 'xgb_predicted' in df:choices['XGBoost']='xgb_predicted'
    per=[]
    for name,column in choices.items():
        per.append({'method':name,'column':column,**metrics(df['actual'],df[column])})

    # Fair comparison: all methods on precisely the SAME timestamp subset.
    cols=list(choices.values())
    valid=df[['actual']+cols].replace([np.inf,-np.inf],np.nan).notna().all(axis=1)
    common=df.loc[valid]
    common_metrics=[{'method':name,'column':col,**metrics(common['actual'],common[col])}
                    for name,col in choices.items()]
    output=results/'validation_v2'
    output.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(per).to_csv(output/'metrics_available_rows.csv',index=False)
    pd.DataFrame(common_metrics).to_csv(output/'metrics_same_rows.csv',index=False)
    df.to_csv(output/'test_predictions_with_baselines.csv',index=False)

    # Reference catalogue is NOT an official station registry.
    training=raw.loc[raw['Datetime']<pd.Timestamp('2025-01-01')]
    # Limit the catalogue to coordinates that actually appear in the evaluated model's tests.
    # Original AIR.csv can contain extra source sites absent from the cleaned/trained 28.
    evaluated_coords=df[['Latitude','Longitude']].drop_duplicates()
    training=training.merge(evaluated_coords,on=['Latitude','Longitude'],how='inner',validate='many_to_one')
    locs=(training.groupby(['Latitude','Longitude'],as_index=False)
            .agg(observations=('Datetime','size'),first_seen=('Datetime','min'),last_seen=('Datetime','max')))
    locs.to_csv(output/'trained_coordinate_catalog.csv',index=False)
    report={'prediction_file':prediction_path.name,'saved_model_label':label,
            'source_file':src_path.name,'total_test_rows':int(len(df)),
            'common_rows_all_methods':int(len(common)),
            'common_fraction':round(len(common)/len(df),4) if len(df) else 0,
            'source_ambiguous_duplicate_station_hours_excluded':duplicate_history,
            'unique_training_coordinate_sites':len(locs),
            'seasonal_definition':'PM2.5 at target_time - 24h, same exact location',
            'leakage_check':'target_time is exactly one hour after Datetime when supplied',
            'warnings':[]}
    if len(common)<len(df):report['warnings'].append('Some methods lack predictions for all rows; use metrics_same_rows.csv for comparisons')
    if prediction_path.name != 'test_predictions_final.csv':report['warnings'].append('Fallback legacy file cannot be represented as verified final Random Forest results')
    # Preserve anomaly decisions as model-based *candidates*, never verified events.
    episode_file = next((p for p in (
        results/'anomaly_episodes_final.csv',
        results/'anomaly_episodes.csv',
        results/'anomaly_episodes(1).csv') if p.is_file()), None)
    if episode_file is not None:
        eps=pd.read_csv(episode_file,low_memory=False)
        if 'assessment' in eps.columns:
            counts=(eps['assessment'].fillna('Unassessed')
                    .value_counts().rename_axis('assessment').reset_index(name='episodes'))
            counts.to_csv(output/'anomaly_episode_assessment_counts.csv',index=False)
        eps['scientific_status']='Flagged candidate; field confirmation not established'
        eps['review_note']='Requires independent pollution/meteorology/sensor evidence'
        eps.to_csv(output/'anomaly_episode_review_queue.csv',index=False)
        report['episode_source']=episode_file.name
        report['episode_count_in_file']=len(eps)
        report['episode_classification']='Algorithmic assessments, NOT confirmed events'
        if episode_file.name!='anomaly_episodes_final.csv':
            report['warnings'].append('Anomaly episodes come from non-final file: '+episode_file.name)
    (output/'audit.json').write_text(json.dumps(report,indent=2,default=str),encoding='utf-8')
    print('RESULTS:',output)
    print('MODEL FILE:',label)
    print('COMMON ROWS:',len(common),'/',len(df))
    print(pd.DataFrame(common_metrics).to_string(index=False))
    for w in report['warnings']:print('WARNING:',w)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--results',default=r'C:\Users\TECH-GENIUSES\final_project_results')
    p.add_argument('--raw-file',default=None)
    p.add_argument('--predictions',default=None)
    a=p.parse_args()
    run(Path(a.results),a.raw_file,a.predictions)
