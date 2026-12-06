# Final Government Edition — what changed

## Decision

**One stakeholder: Government.** No Civilian tab, Researcher tab or role-selector workflow. All technical research is treated as a government investigation module.

## Why this uses the larger archived project as its frontend base

The previously uploaded `lalalal.zip.zip` contained a richer single-application web frontend, station maps and web-native MySQL CRUD, historical archive filtering, comparisons, anomaly review and status pages. V7.1's three-role frontend would have required duplicating many of these sections. The new Government Edition retains the richer functional web frontend and incorporates V7.1's reviewed scientific safeguards.

## Changes made

1. Renamed/reorganized the HTML navigation entirely for **Government** monitoring and investigation (10 pages, 1 stakeholder).
2. Added an explicit **14-area curated urban priority list** with a warning that it is **not population-density based**.
3. Added a **Possible pollution-source indicators** panel and a pure Python API with cautious, testable screening rules. It never asserts confirmed causes or CPCB categories for single-hour modelled inputs.
4. Included optional solar radiation input from Open-Meteo, so ozone/photochemical hints require actual modelled sunlight evidence. No fabricated sunlight when unavailable.
5. Applied a **50 km historical-site screening restriction** before running experimental XGBoost PM2.5 inference; current modelled data remain available regardless of forecast coverage.
6. Preserved the original government MySQL archive and its **research_notes CRUD**; official imported values are read-only.
7. Included selected saved **SHAP, K-Means, anomaly and model-evaluation artifacts** plus an archived trained XGBoost joblib. Omitted the original giant Random Forest model and raw training-data files to reduce ZIP size.
8. Added a `web_server.py` launcher for the familiar `python web_server.py` command, complete Windows setup notes, a presentation deck, a demonstration script and a final checklist.
9. Added Government-only acceptance tests and preserved the old backend/model/data tests.

## Tests

105 offline Python tests passed, plus Python compile checks, JavaScript syntax checks, a FastAPI TestClient route smoke test and a real local Uvicorn HTTP route smoke test. No live private MySQL or provider integration from the student's Windows computer was performed in this build environment.

## Remaining before actual submission

The team must confirm the local MySQL connection, real Open-Meteo/CAMS responses, optional XGBoost API response, Leaflet map tiles, and a full notes CRUD demonstration on the actual Windows machine. Add real team names to the PPT, capture live screenshots and rehearse. These steps cannot be verified solely through offline tests.
