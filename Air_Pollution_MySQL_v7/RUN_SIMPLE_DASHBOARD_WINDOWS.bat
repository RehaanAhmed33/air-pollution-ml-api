@echo off
cd /d "%~dp0"
python check_mysql.py
if errorlevel 1 (
    echo MySQL setup is incomplete. See README_MYSQL.md
    pause
    exit /b 1
)
python -m streamlit run simple_location_dashboard.py
pause
