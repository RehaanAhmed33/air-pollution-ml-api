@echo off
cd /d "%~dp0"
python -m pip install -r requirements_web.txt
if errorlevel 1 (
    echo Python dependency installation failed. See README_V7_1_CHANGES.md
    pause
    exit /b 1
)
echo.
echo Open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop.
python web_server.py
pause
