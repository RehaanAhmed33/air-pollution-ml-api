# V4 update: every archived geocoded station can be selected on the map or forecasting page for location-specific modelled inputs. See `README_STATION_SELECTION_V4.md`.

# START HERE — Government Edition

Use **`README_WINDOWS_START.md`** for Windows/Anaconda Prompt commands.

Run `python -m pip install -r requirements_web.txt`, then `python check_mysql.py`, then `python web_server.py` in the **same prompt** after setting local MySQL credentials. Open `http://127.0.0.1:8000`.

The website is for **ONE stakeholder: Government**. It includes priority cities, station map, seven modelled pollutants, possible-source indicators, XGBoost PM2.5 forecasting, historical anomaly/SHAP evidence and MySQL investigation-note CRUD.

Read `DEMO_SCRIPT.md` for the exam demonstration and `SUBMISSION_CHECKLIST.md` before final review.
