"""Read genuine saved XGBoost *historical test* predictions.

No synthetic model outputs, no training and no claim of current/live inference.
A result is only available where the user's existing evaluation saved it.
"""
from __future__ import annotations

import os
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
import pandas as pd

MAX_SITE_KM = 50.0  # Conservative project display cutoff, not a validated accuracy guarantee.
NEEDED = {'target_time', 'xgb_predicted'}
SELECTED = {
    'site', 'Latitude', 'Longitude', 'Datetime', 'target_time', 'actual',
    'xgb_predicted', 'persistence_pred', 'predicted',
}


def candidate_results_dirs(project_dir: Path) -> list[Path]:
    """Use portable locations; never depend on a particular Windows username."""
    project_dir = Path(project_dir)
    raw = [
        os.getenv('AIR_PROJECT_RESULTS', ''),
        project_dir / 'historical_results',
        project_dir / 'final_project_results',
        project_dir / 'validation_v2',
        project_dir,
        project_dir.parent / 'final_project_results',
        Path.home() / 'final_project_results',
    ]
    out = []
    for element in raw:
        if not element:
            continue
        folder = Path(element).expanduser()
        if folder not in out:
            out.append(folder)
    return out


def find_prediction_files(project_dir: Path):
    """Return (path, companion) for archived XGBoost forecasts; never RF alone."""
    for root in candidate_results_dirs(project_dir):
        for p in (root / 'validation_v2' / 'test_predictions_with_baselines.csv',
                  root / 'test_predictions_with_baselines.csv'):
            if p.is_file() and 'xgb_predicted' in pd.read_csv(p, nrows=0).columns:
                return p, None
        xgb = root / 'xgboost_test_predictions.csv'
        if xgb.is_file():
            for other in ('test_predictions_final.csv', 'test_predictions.csv'):
                companion = root / other
                if companion.is_file():
                    return xgb, companion
            return xgb, None
    return None, None


def _site_coordinates(series: pd.Series):
    parts = series.astype(str).str.extract(r'^\s*(-?\d+(?:\.\d+)?)_(-?\d+(?:\.\d+)?)\s*$')
    return pd.to_numeric(parts[0], errors='coerce'), pd.to_numeric(parts[1], errors='coerce')


def load_saved_xgboost(path: str | Path, companion: str | Path | None = None) -> pd.DataFrame:
    """Load and validate true saved XGBoost outputs (never infer from RF numbers)."""
    path = Path(path)
    header = pd.read_csv(path, nrows=0).columns.tolist()
    if not NEEDED.issubset(header):
        raise ValueError('Not a saved XGBoost results file: requires target_time and xgb_predicted.')
    df = pd.read_csv(path, usecols=lambda c: c in SELECTED, low_memory=False)
    if companion is not None and not {'actual', 'Latitude', 'Longitude'}.issubset(df.columns):
        companion = Path(companion)
        header2 = set(pd.read_csv(companion, nrows=0).columns)
        if not {'site','target_time'}.issubset(header2):
            raise ValueError('The companion test file lacks site and target_time.')
        rhs_cols = [c for c in ['site','target_time','Latitude','Longitude','Datetime','actual','persistence_pred'] if c in header2 and c not in df.columns]
        if {'site','target_time'}.issubset(df.columns):
            rhs_cols = list(dict.fromkeys(['site','target_time'] + rhs_cols))
            right = pd.read_csv(companion, usecols=rhs_cols, low_memory=False)
            if right.duplicated(['site','target_time']).any():
                raise ValueError('Duplicate site/time rows in the companion results file.')
            if df.duplicated(['site','target_time']).any():
                raise ValueError('Duplicate XGBoost site/time forecasts.')
            df = df.merge(right, how='left', on=['site','target_time'],validate='one_to_one')
    if 'site' not in df:
        if {'Latitude','Longitude'}.issubset(df):
            df['site'] = df['Latitude'].astype(str) + '_' + df['Longitude'].astype(str)
        else:
            raise ValueError('Saved predictions must include site, or latitude/longitude.')
    if 'Latitude' not in df or 'Longitude' not in df:
        lat, lon = _site_coordinates(df['site'])
        if 'Latitude' not in df: df['Latitude'] = lat
        if 'Longitude' not in df: df['Longitude'] = lon
    df['Latitude'] = pd.to_numeric(df['Latitude'], errors='coerce')
    df['Longitude'] = pd.to_numeric(df['Longitude'], errors='coerce')
    df['xgb_predicted'] = pd.to_numeric(df['xgb_predicted'], errors='coerce')
    df['target_time'] = pd.to_datetime(df['target_time'], errors='coerce')
    if 'Datetime' in df.columns:
        df['Datetime'] = pd.to_datetime(df['Datetime'],errors='coerce')
        bad = df['Datetime'].notna() & ((df['target_time'] - df['Datetime']) != pd.Timedelta(hours=1))
        if bad.any():
            raise ValueError('Target times are not one hour after model input times.')
    if 'actual' in df:
        df['actual'] = pd.to_numeric(df['actual'], errors='coerce')
    bad_duplicates = df.duplicated(['site','target_time'])
    if bad_duplicates.any():
        raise ValueError(f'{int(bad_duplicates.sum())} duplicate saved XGBoost forecast times.')
    df = df.dropna(subset=['Latitude','Longitude','target_time','xgb_predicted'])
    df = df[(df['Latitude'].between(-90,90)) & (df['Longitude'].between(-180,180)) & (df['xgb_predicted'].between(0,100000))]
    if df.empty:
        raise ValueError('No valid saved XGBoost predictions found.')
    return df.sort_values(['site','target_time']).reset_index(drop=True)


def haversine_km(lat1,lon1,lat2,lon2):
    dlat = radians(float(lat2)-float(lat1))
    dlon = radians(float(lon2)-float(lon1))
    a = sin(dlat/2)**2 + cos(radians(float(lat1)))*cos(radians(float(lat2)))*sin(dlon/2)**2
    return 6371.0088 * 2 * asin(min(1.,sqrt(a)))


def closest_historical_site(df, lat, lon, maximum_km=MAX_SITE_KM):
    """Find closest site with actual saved XGB predictions; no spatial extrapolation."""
    sites = df[['site','Latitude','Longitude']].drop_duplicates('site').copy()
    sites['distance_km'] = [haversine_km(lat,lon,a,b) for a,b in zip(sites.Latitude,sites.Longitude)]
    sites = sites.sort_values('distance_km')
    if sites.empty: return None
    found = sites.iloc[0]
    if float(found['distance_km']) > maximum_km:
        return None
    return {'site':str(found['site']),'latitude':float(found['Latitude']),
            'longitude':float(found['Longitude']), 'distance_km':float(found['distance_km'])}


def historical_window(df, site, limit=96):
    subset = df.loc[df['site'].astype(str) == str(site)].sort_values('target_time')
    return subset.tail(limit).copy()
