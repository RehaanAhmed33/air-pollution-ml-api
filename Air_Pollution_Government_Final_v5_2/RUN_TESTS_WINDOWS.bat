@echo off
cd /d "%~dp0"
python -m pip install pytest
python -m pytest -q tests_government tests_web tests tests_live tests_simple tests_mysql tests_alert tests_xgboost
pause
