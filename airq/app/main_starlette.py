"""Dependency-light fallback with the SAME endpoints/JSON as main.py (Starlette only).
Used when FastAPI isn't installed.  Run:  uvicorn app.main_starlette:app --port 8000"""
from pathlib import Path
from starlette.applications import Starlette
from starlette.responses import JSONResponse, FileResponse
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
from . import service

STATIC = Path(__file__).parent / "static"

async def _post(request, fn, keys):
    try:
        b = await request.json()
        for k in keys:
            if k not in b: return JSONResponse({"detail": f"missing field: {k}"}, 422)
        return JSONResponse(fn(*[b[k] for k in keys]))
    except ValueError as e:
        return JSONResponse({"detail": str(e)}, 422)
    except Exception as e:
        return JSONResponse({"detail": f"bad request: {e}"}, 400)

async def health(r): return JSONResponse({"status": "ok"})
async def model_info(r): return JSONResponse(service.info())
async def sample(r):
    s = r.query_params.get("seed"); return JSONResponse(service.sample(int(s) if s else None))
async def predict(r): return await _post(r, service.predict, ["timestamp", "co_history", "prev_hour"])
async def anomaly(r): return await _post(r, service.check_anomaly, ["timestamp", "co_history", "prev_hour", "actual"])
async def index(r): return FileResponse(STATIC / "index.html")

app = Starlette(routes=[Route("/", index), Route("/health", health), Route("/model-info", model_info), Route("/sample", sample),
    Route("/predict", predict, methods=["POST"]), Route("/anomaly-check", anomaly, methods=["POST"]),
    Mount("/static", StaticFiles(directory=STATIC))])
