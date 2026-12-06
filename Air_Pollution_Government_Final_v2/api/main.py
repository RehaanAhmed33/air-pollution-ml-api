"""Air Pollution XGBoost FastAPI service.

Keeps the original /predict endpoint, and adds /predict-raw which derives
engineered features from a 16-column current observation and *actual* station
history (168 consecutive previous hourly PM2.5 measurements).

Do not treat this as a live-data provider: it does not fetch CPCB observations.
"""
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from fastapi import Body, FastAPI, HTTPException
from pydantic import BaseModel, Field
from feature_builder import build_features
from station_services import (distance_km, fetch_weather, fetch_nearby_openaq,
                              fetch_latest_openaq, nearest_training_location)
from pollution_sources import fetch_cpcb_nearby, fetch_modelled_air_quality

MODEL_FILE = Path(__file__).parent / "xgboost_advanced.joblib"
bundle = joblib.load(MODEL_FILE)
model = bundle["model"]
imputer = bundle["imputer"]
features = list(bundle["features"])

app = FastAPI(
    title="Air Pollution Prediction API",
    description="One-hour-ahead PM2.5 forecasting using saved XGBoost",
    version="1.1",
)


class PredictionRequest(BaseModel):
    # Backward-compatible 32-feature endpoint.
    features: dict[str, float]


class Observation(BaseModel):
    # The ORIGINAL 16 source fields. Datetime counts as one field.
    Latitude: float
    Longitude: float
    Datetime: datetime
    Temp_2m_C: float
    Humidity_Percent: float
    Wind_Speed_10m_kmh: float
    Wind_Dir_10m: float
    Precipitation_mm: float
    Pressure_MSL_hPa: float
    PM2_5_ugm3: float
    PM10_ugm3: float
    CO_ugm3: float
    NO2_ugm3: float
    SO2_ugm3: float
    O3_ugm3: float
    Dust_ugm3: float


class HistoricalPM25(BaseModel):
    Datetime: datetime
    PM2_5_ugm3: float


class RawPredictionRequest(BaseModel):
    observation: Observation
    # Chronologically ordered, oldest first. 168 consecutive preceding hours.
    pm25_history: list[HistoricalPM25]


def _predict_prepared(feature_values: dict[str, float]) -> dict:
    missing = [name for name in features if name not in feature_values]
    extra = [name for name in feature_values if name not in features]
    if missing or extra:
        raise HTTPException(
            status_code=422,
            detail={"missing_features": missing, "unexpected_features": extra},
        )

    input_data = pd.DataFrame(
        [[feature_values[name] for name in features]], columns=features
    )
    if not np.isfinite(input_data.to_numpy(dtype=float)).all():
        raise HTTPException(
            status_code=422, detail="All input values must be finite numbers."
        )

    processed = imputer.transform(input_data).astype(np.float32)
    log_prediction = float(model.predict(processed)[0])
    if not np.isfinite(log_prediction):
        raise HTTPException(
            status_code=500, detail="The model returned an invalid result."
        )
    result = max(0.0, float(np.expm1(log_prediction)))
    return {
        "model": "XGBoost",
        "prediction_type": "One-hour-ahead PM2.5",
        "predicted_pm25_ugm3": round(result, 2),
        "unit": "ug/m3",
    }


@app.get("/")
def home():
    return {
        "message": "Air Pollution ML API is working!",
        "model": "XGBoost",
        "docs": "/docs",
        "simplified_prediction_endpoint": "/predict-raw",
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": True,
        "number_of_features": len(features),
    }


@app.get("/features")
def get_features():
    return {"required_features": features}


def _example_values() -> dict[str, float]:
    # These are synthetic DEMO readings, not live sensor measurements.
    hour, weekday, month, wind_direction = 17, 4, 11, 90
    sample = {
        "Latitude": 17.385,
        "Longitude": 78.4867,
        "Temp_2m_C": 30,
        "Humidity_Percent": 55,
        "Wind_Speed_10m_kmh": 8,
        "Wind_Dir_10m": wind_direction,
        "Precipitation_mm": 0,
        "Pressure_MSL_hPa": 1012,
        "PM2_5_ugm3": 65,
        "PM10_ugm3": 100,
        "CO_ugm3": 650,
        "NO2_ugm3": 25,
        "SO2_ugm3": 8,
        "O3_ugm3": 40,
        "Dust_ugm3": 30,
        "hour_sin": np.sin(2 * np.pi * hour / 24),
        "hour_cos": np.cos(2 * np.pi * hour / 24),
        "dow_sin": np.sin(2 * np.pi * weekday / 7),
        "dow_cos": np.cos(2 * np.pi * weekday / 7),
        "month_sin": np.sin(2 * np.pi * (month - 1) / 12),
        "month_cos": np.cos(2 * np.pi * (month - 1) / 12),
        "wind_sin": np.sin(np.deg2rad(wind_direction)),
        "wind_cos": np.cos(np.deg2rad(wind_direction)),
        "pm25_lag_1": 60,
        "pm25_lag_3": 52,
        "pm25_lag_6": 48,
        "pm25_lag_12": 43,
        "pm25_lag_24": 57,
        "pm25_lag_48": 55,
        "pm25_lag_168": 45,
        "pm25_mean_6": 58,
        "pm25_mean_24": 54,
        "pm25_mean_168": 52,
    }
    return {name: float(sample[name]) for name in features if name in sample}


@app.get("/example")
def example():
    sample = _example_values()
    if set(sample) != set(features):
        raise HTTPException(
            status_code=500,
            detail={"unsupported_example_features": [
                name for name in features if name not in sample
            ]},
        )
    return {"features": sample}


@app.post("/predict")
def predict(request: PredictionRequest):
    """Original endpoint: accepts all saved-model features directly."""
    return _predict_prepared(request.features)


def _derive_features(raw: RawPredictionRequest) -> dict[str, float]:
    obs = raw.observation
    history = raw.pm25_history

    # The model needs lag 168. No data source was included in the Joblib bundle.
    if len(history) != 168:
        raise HTTPException(
            status_code=422,
            detail=(
                "Exactly 168 consecutive hourly PM2.5 readings immediately "
                "before the current observation are required. "
                "Your saved model does not contain station history."
            ),
        )

    # Validate timestamps against the current observation, rather than
    # silently treating an old/non-hourly reading as a recent lag.
    for i, row in enumerate(history):
        expected = obs.Datetime - timedelta(hours=168 - i)
        if row.Datetime != expected:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Historical row {i + 1} must have timestamp "
                    f"{expected.isoformat()}, but received "
                    f"{row.Datetime.isoformat()}. Provide actual contiguous "
                    "same-station hourly readings, oldest first."
                ),
            )

    # model_dump works with current Pydantic/FastAPI versions.
    obs_values = obs.model_dump()
    current_time = obs_values.pop("Datetime")
    history_values = [row.PM2_5_ugm3 for row in history]

    if not all(np.isfinite(float(v)) for v in obs_values.values()):
        raise HTTPException(status_code=422, detail="Current values must be finite.")
    if not np.isfinite(np.array(history_values, dtype=float)).all():
        raise HTTPException(status_code=422, detail="History must be finite.")
    if obs.PM2_5_ugm3 < 0 or any(v < 0 for v in history_values):
        raise HTTPException(status_code=422, detail="PM2.5 cannot be negative.")

    dt = current_time
    hour = dt.hour
    weekday = dt.weekday()  # Monday=0, as in pandas .dt.day_of_week
    month = dt.month
    wind_rad = np.deg2rad(obs.Wind_Dir_10m)

    engineered = {
        **obs_values,
        "hour_sin": float(np.sin(2 * np.pi * hour / 24)),
        "hour_cos": float(np.cos(2 * np.pi * hour / 24)),
        "dow_sin": float(np.sin(2 * np.pi * weekday / 7)),
        "dow_cos": float(np.cos(2 * np.pi * weekday / 7)),
        "month_sin": float(np.sin(2 * np.pi * (month - 1) / 12)),
        "month_cos": float(np.cos(2 * np.pi * (month - 1) / 12)),
        "wind_sin": float(np.sin(wind_rad)),
        "wind_cos": float(np.cos(wind_rad)),
    }

    for lag in (1, 3, 6, 12, 24, 48, 168):
        engineered[f"pm25_lag_{lag}"] = float(history_values[-lag])
    for window in (6, 24, 168):
        # Notebook rolling means include the *current* PM2.5 reading.
        values = history_values[-(window - 1):] + [obs.PM2_5_ugm3]
        engineered[f"pm25_mean_{window}"] = float(np.mean(values))

    # Always use feature names/order recorded inside the actual saved bundle.
    return {name: float(engineered[name]) for name in features if name in engineered}


@app.post("/predict-raw")
def predict_raw(request: RawPredictionRequest):
    """Accept 16 raw fields + 168 preceding real PM2.5 readings.

    This automates feature engineering, but cannot invent historical data.
    """
    derived = build_features(request.observation.model_dump(), [row.model_dump() for row in request.pm25_history], features)
    if set(derived) != set(features):
        raise HTTPException(
            status_code=500,
            detail={
                "message": "Saved model uses features this API cannot reconstruct.",
                "unavailable_feature_names": [
                    name for name in features if name not in derived
                ],
            },
        )
    result = _predict_prepared(derived)
    result.update({
        "observation_time": request.observation.Datetime.isoformat(),
        "forecast_time": (
            request.observation.Datetime + timedelta(hours=1)
        ).isoformat(),
        "derived_model_features": len(derived),
        "history_points_used": len(request.pm25_history),
    })
    return result


@app.get("/example-raw")
def example_raw():
    """Full synthetic payload to copy into POST /predict-raw for testing."""
    current_time = datetime(2026, 11, 20, 17, 0)  # Friday (weekday 4)
    current = {
        "Latitude": 17.385,
        "Longitude": 78.4867,
        "Datetime": current_time.isoformat(),
        "Temp_2m_C": 30,
        "Humidity_Percent": 55,
        "Wind_Speed_10m_kmh": 8,
        "Wind_Dir_10m": 90,
        "Precipitation_mm": 0,
        "Pressure_MSL_hPa": 1012,
        "PM2_5_ugm3": 65,
        "PM10_ugm3": 100,
        "CO_ugm3": 650,
        "NO2_ugm3": 25,
        "SO2_ugm3": 8,
        "O3_ugm3": 40,
        "Dust_ugm3": 30,
    }
    history = [
        {
            "Datetime": (current_time - timedelta(hours=168 - i)).isoformat(),
            "PM2_5_ugm3": float(46 + (i % 24) * 0.4),
        }
        for i in range(168)
    ]
    return {"observation": current, "pm25_history": history}

# -----------------------------------------------------------------
# V2: Location services and *strict* location-aware forecast.
# The pollutant provider integration remains explicit, not guessed.
# -----------------------------------------------------------------
from typing import Dict

CATALOG = Path(__file__).parent / 'training_site_coordinates.csv'
POLLUTANTS=('PM2_5_ugm3','PM10_ugm3','CO_ugm3','NO2_ugm3','SO2_ugm3','O3_ugm3','Dust_ugm3')

class StationMeasurement(BaseModel):
    value: float
    unit: str
    observed_at: datetime  # station local time (India Standard Time)
    averaging_period: str  # only '1h' can currently be accepted for forecasting

class LocationForecastRequest(BaseModel):
    user_latitude: float
    user_longitude: float
    station_latitude: float
    station_longitude: float
    station_id: str = Field(min_length=1)
    station_provider: str = Field(min_length=1)
    observation_time_ist: datetime
    station_pollutants: Dict[str,StationMeasurement]
    pm25_history: list[HistoricalPM25]

@app.get('/weather')
def weather(latitude: float, longitude: float):
    try:return fetch_weather(latitude, longitude)
    except ValueError as ex:raise HTTPException(status_code=422,detail=str(ex))
    except RuntimeError as ex:raise HTTPException(status_code=503,detail=str(ex))

@app.get('/nearby-stations')
def nearby_stations(latitude: float,longitude: float,radius_km: float=20):
    if not(-90<=latitude<=90 and -180<=longitude<=180):
        raise HTTPException(status_code=422,detail='Invalid coordinates')
    try:
        candidates=fetch_nearby_openaq(latitude,longitude,radius_km=radius_km)
        return {'source':'OpenAQ v3','stations':candidates,
                'note':'OpenAQ-listed stations are NOT automatically verified as CPCB-managed'}
    except ValueError as ex:raise HTTPException(status_code=503,detail=str(ex))
    except RuntimeError as ex:raise HTTPException(status_code=503,detail=str(ex))

@app.get('/station-latest/{location_id}')
def station_latest(location_id:int):
    try:
        return {'source':'OpenAQ v3','measurements':fetch_latest_openaq(location_id),
                'forecast_use':'DISPLAY ONLY: averaging periods and 168-hour history not verified'}
    except ValueError as ex:raise HTTPException(status_code=422,detail=str(ex))
    except RuntimeError as ex:raise HTTPException(status_code=503,detail=str(ex))

@app.get('/coverage')
def coverage(latitude:float,longitude:float):
    try:return nearest_training_location(latitude,longitude,CATALOG)
    except ValueError as ex:raise HTTPException(status_code=503,detail=str(ex))

@app.post('/predict-location')
def predict_location(request:LocationForecastRequest):
    """Strict end-to-end prediction. Requires genuine station readings and 168h history.

    This endpoint fetches current *weather*, but it does not pretend that
    latest AQI summaries constitute contiguous hourly pollutant history.
    A display-only OpenAQ latest feed is separately available.
    """
    loc=request
    if not(-90<=loc.user_latitude<=90 and -180<=loc.user_longitude<=180
           and -90<=loc.station_latitude<=90 and -180<=loc.station_longitude<=180):
        raise HTTPException(status_code=422,detail='Invalid coordinates')
    dist=distance_km(loc.user_latitude,loc.user_longitude,loc.station_latitude,loc.station_longitude)
    if dist>25:
        raise HTTPException(status_code=422,detail=f'Station is {dist:.1f} km from location; maximum project radius is 25 km')
    try:coverage_info=nearest_training_location(loc.station_latitude,loc.station_longitude,CATALOG)
    except ValueError as ex:raise HTTPException(status_code=503,detail=str(ex))
    if not coverage_info['within_50km']:
        raise HTTPException(status_code=422,detail='Station is over 50 km from all evaluated training sites; forecast refused')
    if loc.observation_time_ist.tzinfo is not None:
        raise HTTPException(status_code=422,detail='Use station-local naive ISO timestamps in IST consistently')
    missing=[name for name in POLLUTANTS if name not in loc.station_pollutants]
    if missing:
        raise HTTPException(status_code=422,detail={'missing_station_pollutants':missing,
           'note':'No synthetic pollutant substitution; validated imputation is future work'})
    current={}
    for field in POLLUTANTS:
        m=loc.station_pollutants[field]
        if m.observed_at.tzinfo is not None:
            raise HTTPException(status_code=422,detail='Use naive station-local IST measurement timestamps')
        if abs((m.observed_at-loc.observation_time_ist).total_seconds())>3600:
            raise HTTPException(status_code=422,detail=f'{field} observation outside ±1h window')
        if m.averaging_period!='1h':
            raise HTTPException(status_code=422,detail=f'{field} not verified as compatible 1-hour measurement')
        v=float(m.value)
        if m.unit in ('µg/m³','ug/m3','µg/m3'):
            pass
        elif field=='CO_ugm3' and m.unit in ('mg/m³','mg/m3'):
            v*=1000
        else:
            raise HTTPException(status_code=422,detail=f'{field} incompatible unit: {m.unit}')
        if not np.isfinite(v) or v<0:
            raise HTTPException(status_code=422,detail=f'{field} invalid numeric reading')
        current[field]=v
    try:weather_data=fetch_weather(loc.station_latitude,loc.station_longitude)
    except ValueError as ex:raise HTTPException(status_code=422,detail=str(ex))
    except RuntimeError as ex:raise HTTPException(status_code=503,detail=str(ex))
    try:wt=datetime.fromisoformat(weather_data['time_ist'])
    except ValueError:raise HTTPException(status_code=503,detail='Weather time invalid')
    if abs((wt-loc.observation_time_ist).total_seconds())>3600:
        raise HTTPException(status_code=422,detail='Weather timestamp is not within one hour of station observation time')
    raw={'Latitude':loc.station_latitude,'Longitude':loc.station_longitude,
         'Datetime':loc.observation_time_ist,**weather_data['values'],**current}
    try:
        engineered=build_features(raw,[h.model_dump() for h in loc.pm25_history],features)
    except ValueError as ex:raise HTTPException(status_code=422,detail=str(ex))
    result=_predict_prepared(engineered)
    result.update({'station_id':loc.station_id,'station_provider':loc.station_provider,
                   'user_to_station_km':round(dist,2),'nearest_training_site':coverage_info,
                   'weather_time_ist':weather_data['time_ist'],
                   'observation_time_ist':loc.observation_time_ist.isoformat(),
                   'forecast_time_ist':(loc.observation_time_ist+timedelta(hours=1)).isoformat(),
                   'history_count':168,'feature_schema_version':'xgb-32-v1',
                   'input_status':'Station-supplied readings; API does not verify provider ownership',
                   'confidence_status':'Not externally validated for live conditions'})
    return result


# -----------------------------------------------------------------
# V3: Honest pollutant-source integrations (display / inspection only).
# -----------------------------------------------------------------
@app.get("/monitoring/cpcb")
def monitoring_cpcb(latitude: float, longitude: float, radius_km: float = 25,
                    state_filter: str = "", city_filter: str = ""):
    """CPCB-sourced OGD summaries, NOT certified 1h model inputs.

    Requires DATA_GOV_IN_API_KEY environment variable on the API server.
    This route does not invoke the forecasting model.
    """
    try:
        stations = fetch_cpcb_nearby(latitude, longitude, radius_km=radius_km,
                                     state_filter=state_filter, city_filter=city_filter)
    except ValueError as ex:
        # Invalid query coordinates are 422; absent credentials are 503.
        status = 503 if "API_KEY" in str(ex) else 422
        raise HTTPException(status_code=status, detail=str(ex))
    except RuntimeError as ex:
        raise HTTPException(status_code=503, detail=str(ex))
    return {
        "source": "CPCB-sourced data.gov.in OGD station summaries",
        "stations": stations,
        "for_forecasting": False,
        "limitations": [
            "individual station operator not independently verified",
            "pollutant averaging periods not verified",
            "latest summaries do not provide 168-hour PM2.5 history",
            "missing dust not silently estimated",
        ],
    }


@app.get("/monitoring/modelled-air")
def monitoring_modelled_air(latitude: float, longitude: float):
    """Optional informational CAMS estimates, never labelled as measured."""
    try:
        return fetch_modelled_air_quality(latitude, longitude)
    except ValueError as ex:
        raise HTTPException(status_code=422, detail=str(ex))
    except RuntimeError as ex:
        raise HTTPException(status_code=503, detail=str(ex))
