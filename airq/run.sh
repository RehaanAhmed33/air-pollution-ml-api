#!/usr/bin/env bash
# 1) pip install -r requirements.txt   2) ./run.sh
set -e
[ -f models/best_model.joblib ] || python analysis.py          # retrain only if no saved model
APP=app.main
python -c "import fastapi" 2>/dev/null || APP=app.main_starlette  # fallback has identical endpoints
echo "Open http://127.0.0.1:8000  (API docs at /docs when FastAPI is used)"
uvicorn $APP:app --host 0.0.0.0 --port 8000
