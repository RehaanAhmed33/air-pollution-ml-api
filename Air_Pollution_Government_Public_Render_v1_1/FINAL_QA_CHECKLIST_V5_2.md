# Final V5.2 Laptop QA Checklist — Air Pollution Intelligence, G1802

## Launch
- [ ] Use `Air_Pollution_Government_Final_v5_2`, not V4/V5.1.
- [ ] MySQL `python check_mysql.py`: approximately 1 snapshot, 570 stations, 3,990 readings.
- [ ] `python web_server.py` loads `http://127.0.0.1:8000` and status shows MySQL connected.
- [ ] Press Ctrl + Shift + R to clear old browser JavaScript.

## Simplified Government navigation
- [ ] Government Overview appears.
- [ ] **Air Quality & Sources no longer appears as a separate sidebar page**.
- [ ] Government Overview contains seven modelled pollutant cards, PM2.5 hourly changes, weather, possible-source indicators, station coverage and anomaly summary.
- [ ] Searching Hyderabad then a named station updates the same location everywhere.

## Archived records — critical new test
- [ ] Select an archived Hyderabad monitoring station (or another Indian city).
- [ ] The page has a **single pollutant dropdown**, not many checkboxes.
- [ ] Choose PM2.5, then O3 or NO2 and verify the corresponding trend graph changes.
- [ ] Graph is **Open-Meteo/CAMS hourly modelled trend at that station's coordinates**, not fake CPCB history.
- [ ] Archive value is shown separately with its original source timestamp; a single archived observation is not presented as an hourly trend.
- [ ] Missing Open-Meteo input yields an honest unavailable message, NOT repeated or invented points.
- [ ] CSV export includes only the selected pollutant's archived data.
- [ ] Switching stations changes the selected coordinates and modelled trend.

## Station map / forecasts
- [ ] Hyderabad's 14 stations selectable on the map.
- [ ] Delhi/Mumbai station choices work.
- [ ] Forecast station selector uses correct coordinates; local XGBoost generates an experimental PM2.5 number when supported.
- [ ] (0,0) is rejected; a point more than 50 km from study sites cannot generate an experimental forecast.
- [ ] Modelled environmental data and experimental forecast are clearly separated.

## Evidence / database / submission
- [ ] Area Comparison, Anomalies, Model Evaluation & SHAP still work.
- [ ] Government investigation note CRUD works.
- [ ] Report and PPT show project name Air Pollution Intelligence, Group G1802, team and mentor Arti Bhudhiraja.
- [ ] Keep local project backup and complete required report signatures.

**Reminder:** The station archive is sparse. A rising/falling graph from the selected station's actual government sensor would require multiple authentic timestamped observations, not the existing single-day CSV snapshot.

## V5.3 targeted archive verification
- [ ] No "Archive from" or "Archive to" date inputs appear.
- [ ] Selecting a station and one pollutant immediately loads all available archived rows.
- [ ] The separately labelled modelled hourly line graph still loads.
- [ ] "Export selected pollutant" exports the same station/pollutant without a date range.
