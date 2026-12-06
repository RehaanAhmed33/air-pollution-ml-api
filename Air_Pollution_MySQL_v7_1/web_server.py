"""HTTP server for the HTML/CSS/JS front end.

Serves the static site in ./web and a small JSON API under /api.
Built on Starlette, the framework FastAPI itself is built on, so installing
FastAPI (already required by api/requirements.txt) provides everything needed.

Run:   python web_server.py            then open http://127.0.0.1:8000
Env:   RESEARCHER_ACCESS_CODE  optional; when set, researcher endpoints require
                               it in the X-Access-Code header.
       PORT / HOST             optional server address.
"""
from __future__ import annotations

import hmac
import os
from pathlib import Path

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

import web_service as svc

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / 'web'


class SecurityHeaders:
    """Adds conservative response headers to every response."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)

        async def wrapped(message):
            if message['type'] == 'http.response.start':
                headers = list(message.get('headers', []))
                headers += [(b'x-content-type-options', b'nosniff'),
                            (b'referrer-policy', b'strict-origin-when-cross-origin'),
                            (b'x-frame-options', b'SAMEORIGIN')]
                message['headers'] = headers
            await send(message)
        await self.app(scope, receive, wrapped)


def create_app(providers=None, researcher_code=None, results_root=ROOT, station_lookup=None):
    """Build the ASGI app. All data access is injectable for tests."""
    providers = providers or svc.Providers()
    if researcher_code is None:
        researcher_code = os.environ.get('RESEARCHER_ACCESS_CODE', '')
    station_lookup = station_lookup or svc.list_archived_stations

    def reply(data, status=200):
        return JSONResponse(data, status_code=status, headers={'Cache-Control': 'no-store'})

    def guarded(func):
        """Turn service exceptions into clear JSON errors."""
        def handler(request: Request):
            try:
                return reply(func(request))
            except svc.InvalidRequest as exc:
                return reply({'error': str(exc)}, 422)
            except svc.DataUnavailable as exc:
                return reply({'error': str(exc)}, 503)
            except ValueError as exc:
                return reply({'error': str(exc)}, 422)
            except RuntimeError as exc:
                return reply({'error': str(exc)}, 503)
        return handler

    def researcher_only(func):
        def inner(request: Request):
            if researcher_code:
                given = request.headers.get('x-access-code', '')
                if not hmac.compare_digest(given.encode('utf-8'), researcher_code.encode('utf-8')):
                    raise svc.InvalidRequest('Enter the researcher access code to open this page.')
            return func(request)
        return inner

    def coords(request):
        q = request.query_params
        return q.get('lat'), q.get('lon')

    def health(request):
        return {'status': 'ok'}

    def meta(request):
        return {'researcher_code_required': bool(researcher_code),
                'pollutants': list(svc.POLLUTANT_ORDER),
                'pm25_24h_screening_threshold': 60,
                'pm25_category_averaging_hours': 24,
                'researcher_view_access': 'shared_code' if researcher_code else 'open',
                'model_scope': 'PM2.5, one hour ahead',
                'coverage_rule_km': 50}

    def priority(request):
        return {'areas': svc.priority_areas()}

    def overview(request):
        return svc.government_overview(providers)

    def report(request):
        la, lo = coords(request)
        return svc.government_report(providers, la, lo, request.query_params.get('name'))

    def stations(request):
        q = request.query_params
        return station_lookup(q.get('q', ''), q.get('state', ''), q.get('limit', 200))

    def geocode(request):
        from simple_location_service import geocode_india
        return {'results': geocode_india(request.query_params.get('q', ''))}

    def verdict(request):
        la, lo = coords(request)
        return svc.citizen_verdict(providers, la, lo)

    def forecast(request):
        la, lo = coords(request)
        return svc.research_forecast(providers, la, lo, request.query_params.get('pollutant', 'PM2.5'))

    def evidence(request):
        return svc.research_evidence(results_root)

    routes = [
        Route('/api/health', guarded(health)),
        Route('/api/meta', guarded(meta)),
        Route('/api/priority-areas', guarded(priority)),
        Route('/api/government/overview', guarded(overview)),
        Route('/api/government/report', guarded(report)),
        Route('/api/government/stations', guarded(stations)),
        Route('/api/geocode', guarded(geocode)),
        Route('/api/citizen/verdict', guarded(verdict)),
        Route('/api/research/forecast', guarded(researcher_only(forecast))),
        Route('/api/research/evidence', guarded(researcher_only(evidence))),
    ]
    if WEB_DIR.is_dir():
        routes.append(Mount('/', app=StaticFiles(directory=str(WEB_DIR), html=True), name='site'))
    return Starlette(routes=routes, middleware=[Middleware(SecurityHeaders)])


app = create_app()

if __name__ == '__main__':
    import uvicorn
    uvicorn.run('web_server:app', host=os.environ.get('HOST', '127.0.0.1'),
                port=int(os.environ.get('PORT', '8000')), log_level='info')
