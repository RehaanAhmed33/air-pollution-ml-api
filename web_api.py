"""FastAPI integration layer for the new HTML/CSS/JavaScript dashboard.

Run from the project folder:
    python -m uvicorn web_api:app --reload --port 8000

Architecture: browser (web/) -> this API -> web_data.py -> MySQL / existing services.
The browser never connects to MySQL directly. Existing Streamlit, api/main.py and ML
files are not modified.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import web_data as wd
from government_rules import inside_india_box
from station_notes_db import create_note, update_note, delete_note, read_notes, station_options, CATEGORIES

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'
VERSION = '5.3.2-government-public-archive'

app = FastAPI(title='Government Air Pollution Intelligence API', version=VERSION,
              description='Integration layer between the HTML dashboard and existing project services.')

origins = [o.strip() for o in os.environ.get(
    'WEB_CORS_ORIGINS', 'http://127.0.0.1:8000,http://localhost:8000').split(',') if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=['GET', 'POST', 'PUT', 'DELETE'], allow_headers=['Content-Type'])


@app.exception_handler(RuntimeError)
async def runtime_error_handler(_request, exc: RuntimeError):
    return _json_error(503, str(exc))


@app.exception_handler(ValueError)
async def value_error_handler(_request, exc: ValueError):
    return _json_error(422, str(exc))


@app.exception_handler(FileNotFoundError)
async def missing_file_handler(_request, exc: FileNotFoundError):
    return _json_error(404, str(exc))


def _json_error(status: int, message: str):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=status, content={'detail': message})


def _check_coords(lat: float, lon: float):
    # India-only Government demonstration. The rectangle is a coarse geographic
    # operating window, not a national border polygon or proof of station coverage.
    # Forecasting separately enforces the 50 km historical training-site rule.
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise HTTPException(422, 'Latitude must be between -90 and 90; longitude between -180 and 180.')
    if not inside_india_box(lat, lon):
        raise HTTPException(422, 'Location outside supported Indian geographic window (6–37.5°N, 68–97.5°E). Choose an Indian monitoring station or location.')


# ---------- health and status -----------------------------------------------

@app.get('/api/health')
def health():
    archive = wd.db_status()
    # `mysql` retained for backwards compatibility with older frontend code.
    return {'status': 'ok', 'version': VERSION, 'time_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'mode': 'public-read-only', 'archive': archive, 'mysql': archive}


@app.get('/api/system/status')
def system_status():
    return wd.system_status()


# ---------- archive (MySQL) -------------------------------------------------

@app.get('/api/government/priority-areas')
def priority_areas():
    return wd.priority_areas()


class PatternIn(BaseModel):
    values: dict[str, Optional[float]]
    weather: dict[str, Optional[float]] = Field(default_factory=dict)


@app.post('/api/government/possible-sources')
def possible_sources(body: PatternIn):
    return wd.source_pattern_assessment(body.values, body.weather)


@app.get('/api/summary')
def summary():
    return wd.dataset_summary()


@app.get('/api/stations')
def stations():
    with wd.database() as con:
        return {'stations': wd.station_catalog(con),
                'note': 'Pollutant means are government snapshot values; units were not recorded at import.'}


@app.get('/api/stations/options')
def station_choices():
    with wd.database() as con:
        return {'stations': wd.station_options(con)}


@app.get('/api/stations/{station_id}/readings')
def readings(station_id: int, pollutant: Optional[str] = None, start: Optional[str] = None,
             end: Optional[str] = None, granularity: str = Query('raw', pattern='^(raw|daily|weekly|monthly)$')):
    with wd.database() as con:
        rows = wd.station_readings(con, station_id, pollutant, start, end)
    aggregated = wd.aggregate_readings(rows, granularity)
    return {'station_id': station_id, 'pollutant': pollutant, 'rows_returned': len(rows),
            'unit_recorded': False, **aggregated}


@app.get('/api/stations/compare')
def compare(station_ids: str = Query(..., description='Comma-separated station IDs'),
            pollutant: str = Query(...)):
    try:
        ids = [int(s) for s in station_ids.split(',') if s.strip()]
    except ValueError:
        raise HTTPException(422, 'station_ids must be integers separated by commas.')
    with wd.database() as con:
        rows = wd.compare_stations(con, ids, pollutant)
    return {'pollutant': pollutant, 'stations': rows, 'unit_recorded': False,
            'note': 'Government snapshot values, averaged over imported readings. Units and averaging periods not recorded.'}


@app.get('/api/export/readings.csv')
def export_readings(station_id: int, pollutant: Optional[str] = None,
                    start: Optional[str] = None, end: Optional[str] = None):
    with wd.database() as con:
        text = wd.readings_csv(con, station_id, pollutant, start, end)
    return Response(content=text, media_type='text/csv',
                    headers={'Content-Disposition': f'attachment; filename="station_{station_id}_readings.csv"'})


@app.get('/api/export/summary.csv')
def export_summary():
    with wd.database() as con:
        text = wd.summary_csv(con)
    return Response(content=text, media_type='text/csv',
                    headers={'Content-Disposition': 'attachment; filename="station_pollutant_summary.csv"'})


# ---------- location, modelled live data and weather -----------------------

@app.get('/api/locations/suggest')
def suggest_locations(q: str = Query(..., min_length=2, max_length=120)):
    return {'places': wd.location_suggestions(q.strip())}


@app.get('/api/geocode')
def geocode(q: str = Query(..., min_length=2, max_length=120)):
    return {'places': wd.geocode(q.strip())}


@app.get('/api/live')
def live(lat: float, lon: float):
    _check_coords(lat, lon)
    return wd.live_air(lat, lon)


@app.get('/api/weather')
def weather(lat: float, lon: float):
    _check_coords(lat, lon)
    return wd.live_weather(lat, lon)


@app.get('/api/predict')
def predict(lat: float, lon: float):
    _check_coords(lat, lon)
    try:
        return wd.predict_location(lat, lon)
    except ValueError as exc:
        # InputUnavailable is a ValueError: the forecast was refused, not faked.
        raise HTTPException(503, {'status': 'unavailable', 'reason': str(exc)})


# ---------- anomaly review (existing records) ------------------------------

@app.get('/api/anomalies/summary')
def anomaly_summary():
    return wd.anomaly_summary()


@app.get('/api/anomalies')
def anomalies(direction: Optional[str] = None, assessment: Optional[str] = None,
              q: Optional[str] = Query(None, max_length=120), limit: int = Query(500, ge=1, le=1000)):
    return wd.list_anomalies(direction, assessment, q, limit)


@app.get('/api/anomalies/{episode_id}')
def anomaly_episode(episode_id: int):
    try:
        return wd.anomaly_detail(episode_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc))


# ---------- explainable AI: status only, no fabricated results -------------

@app.get('/api/explainability')
def explainability():
    status = wd.system_status()
    by_id = {a['id']: a for a in status['artifacts']}
    return {
        'shap': {'available': by_id['shap']['available'], 'found': by_id['shap']['found']},
        'kmeans': {'available': by_id['kmeans']['available'], 'found': by_id['kmeans']['found']},
        'feature_importance': {'available': by_id['shap']['available'],
                               'note': 'Feature importance is only shown from saved SHAP output.'},
        'note': 'No SHAP or K-Means output has been generated by this application.',
        'missing': status['missing'],
    }


# ---------- research notes CRUD (existing station_notes_db functions) ------

class NoteIn(BaseModel):
    station_id: int
    category: str = Field(min_length=1, max_length=32)
    note: str = Field(min_length=1, max_length=2000)


class NoteUpdate(BaseModel):
    category: str = Field(min_length=1, max_length=32)
    note: str = Field(min_length=1, max_length=2000)


@app.get('/api/notes')
def list_notes(station_id: Optional[int] = None):
    if wd.public_demo_enabled():
        return {'notes': [], 'categories': list(CATEGORIES), 'read_only': True,
                'message': 'Public demo does not store or accept investigation notes.'}
    with wd.database() as con:
        rows = read_notes(con, station_id)
    return {'notes': wd.plain(rows), 'categories': list(CATEGORIES)}


@app.post('/api/notes', status_code=201)
def add_note(body: NoteIn):
    if wd.public_demo_enabled():
        raise HTTPException(403, 'Investigation notes are disabled in the public read-only demo.')
    with wd.database() as con:
        new_id = create_note(con, body.station_id, body.category, body.note)
    return {'id': new_id, 'message': 'Note saved.'}


@app.put('/api/notes/{note_id}')
def edit_note(note_id: int, body: NoteUpdate):
    if wd.public_demo_enabled():
        raise HTTPException(403, 'Investigation notes are disabled in the public read-only demo.')
    with wd.database() as con:
        if not update_note(con, note_id, body.category, body.note):
            raise HTTPException(404, 'Note not found.')
    return {'id': note_id, 'message': 'Note updated.'}


@app.delete('/api/notes/{note_id}')
def remove_note(note_id: int):
    if wd.public_demo_enabled():
        raise HTTPException(403, 'Investigation notes are disabled in the public read-only demo.')
    with wd.database() as con:
        if not delete_note(con, note_id):
            raise HTTPException(404, 'Note not found.')
    return {'id': note_id, 'message': 'Note deleted.'}


# ---------- frontend ---------------------------------------------------------

app.mount('/web', StaticFiles(directory=WEB), name='web')


@app.get('/')
def index():
    return FileResponse(WEB / 'index.html', headers={'Cache-Control': 'no-store, max-age=0'})
