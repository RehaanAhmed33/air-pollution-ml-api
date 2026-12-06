"""FastAPI backend.  Run:  uvicorn app.main:app --host 0.0.0.0 --port 8000
Docs at /docs (auto-generated). Frontend served from /."""
from pathlib import Path
from typing import Dict, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from . import service

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="CO Forecast & Anomaly API", version="1.0")


class PredictIn(BaseModel):
    timestamp: str = Field(..., description="Hour to forecast, e.g. 2005-03-01T19:00")
    co_history: List[Optional[float]] = Field(..., description="6-12 hourly CO(GT) readings, oldest first, ending at t-1")
    prev_hour: Dict[str, float] = Field(..., description="Sensor/weather values at t-1")


class AnomalyIn(PredictIn):
    actual: float = Field(..., description="Observed CO(GT) at the forecast hour")


def _run(fn, *a):
    try:
        return fn(*a)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.get("/health")
def health(): return {"status": "ok"}

@app.get("/model-info")
def model_info(): return service.info()

@app.get("/sample")
def sample(seed: Optional[int] = None): return service.sample(seed)

@app.post("/predict")
def predict(b: PredictIn): return _run(service.predict, b.timestamp, b.co_history, b.prev_hour)

@app.post("/anomaly-check")
def anomaly(b: AnomalyIn): return _run(service.check_anomaly, b.timestamp, b.co_history, b.prev_hour, b.actual)

@app.get("/")
def index(): return FileResponse(STATIC / "index.html")

app.mount("/static", StaticFiles(directory=STATIC), name="static")
