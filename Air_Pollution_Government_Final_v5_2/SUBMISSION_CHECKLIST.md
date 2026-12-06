# Final project check — complete on the demonstration laptop

- [ ] Extract project into a **new** folder and confirm `web_server.py` exists.
- [ ] MySQL80 started, and `MYSQL_*` variables set privately in **the same prompt** used to run the server.
- [ ] `python check_mysql.py`: connection OK; archived rows match the database expected on this laptop.
- [ ] `python web_server.py`: opens `http://127.0.0.1:8000` without port collision.
- [ ] Government Overview: selects a priority urban area (14 curated options) and displays modelled current pollutants.
- [ ] Header search: type `hyd` and select among the city and 14 Hyderabad archived station suggestions; pressing Enter must NOT show only two unrelated geocoder results.
- [ ] Change to another city/station and verify the selected label and coordinates synchronize across Overview, Air Quality and Forecast.
- [ ] Government Overview: one header location search, seven pollutant cards, modelled PM2.5 hourly changes, weather, possible-source indicators and caveats. Manual coordinates are supported on the PM2.5 Forecast page.
- [ ] Monitoring Station Map: city/station/pollutant filters, station pins, exact coordinates and archived values visible; select a station and use Forecast PM2.5 here; map tiles load on demonstration internet.
- [ ] Repeat map and forecast for a different city, e.g., Delhi (57 archived stations).
- [ ] Archived Station Records: select a station, filter/read records, verify source timestamps, export CSV.
- [ ] Area Comparison: test two stations.
- [ ] PM2.5 AI Forecast: eligible area generates forecast, and out-of-coverage input refuses safely.
- [ ] Anomaly Investigations: historical episode list and details open.
- [ ] Model Evaluation & SHAP: displays available saved evidence (not newly trained models).
- [ ] Government Investigation Notes: create → read → edit → delete on a non-sensitive test note.
- [ ] Sources & System Status: explain government archive vs modelled values vs trained model.
- [ ] Capture screenshots of working government workflow, saved figures and MySQL tables for PPT.
- [ ] Every presenter can explain their module and the source/forecast limitations.
- [ ] Archive final source, zip, PPT and run instructions; do not include passwords in any files.

## Verification already done during packaging

- Offline unit/integration tests of data transforms and endpoints.
- Frontend JavaScript syntax check; Python compile check.
- ZIP integrity check and presence of key files.

**Not automatically completed in this environment:** connection to your private MySQL Server, browser interaction on your Windows laptop, live Open-Meteo/API responses and final demonstration rehearsal.

**V5 release note:** Automated offline checks pass; screenshots, live API calls, and real MySQL CRUD on the demo computer remain acceptance requirements.
