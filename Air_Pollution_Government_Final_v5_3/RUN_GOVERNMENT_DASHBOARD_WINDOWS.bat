@echo off
cd /d "%~dp0"
echo Government Air Pollution Intelligence — local demo
if "%MYSQL_USER%"=="" echo MYSQL_USER is not set. Set MySQL environment variables in this window before starting.
if "%MYSQL_PASSWORD%"=="" echo MYSQL_PASSWORD is not set. Set your private password in this window before starting.
echo Running local web app. Open http://127.0.0.1:8000 (or your selected PORT).
python web_server.py
pause
