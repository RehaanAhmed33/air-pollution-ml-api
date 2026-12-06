@echo off
cd /d %~dp0
python -m pip install -r requirements_web.txt
echo.
echo Open http://127.0.0.1:8000 in your browser. Press Ctrl+C here to stop.
python web_server.py
