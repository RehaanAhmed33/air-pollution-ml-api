# Academic evaluator summary — Government Air Pollution Intelligence System

**Stakeholder:** Government environmental authorities and pollution-control agencies (one target stakeholder type). No civilian or researcher view selector. Government users may access model-analysis tools as part of their investigations.

**Problem:** Investigating urban air quality requires combining station coverage, pollutant context, forecasting, possible source-screening, anomalous episodes and documented follow-up. Disparate raw data sources are not directly interchangeable.

**Solution:** Full-stack government decision-support prototype: HTML/CSS/JavaScript + Leaflet/Chart.js UI; Python/FastAPI service; archived CPCB/OGD monitoring records and note CRUD in MySQL; Open-Meteo/CAMS modelled air pollutants/weather; trained XGBoost next-hour PM2.5 inference; historical RF vs XGB evaluation; SHAP and clustering evidence; historical anomaly investigations.

**Algorithm details:** Model uses 32 engineered features including location, weather, pollutants, PM2.5 lags 1/3/6/12/24/48/168 hours and rolling means. Chronological test results appear in `DEMO_SCRIPT.md`. Experimental inference checks a **50 km radius** of historical training sites and never claims identical accuracy on modelled environmental inputs. Other pollutants are monitored but not predicted by new trained ML models.

**Database:** MySQL relational `snapshots`, `stations`, `readings`, `research_notes`. `readings` references `stations` and `snapshots` via foreign keys; notes references stations. CRUD exists only for user-created government investigation notes, preserving official source rows. Expected existing local database: 1 snapshot, 570 station records, 3,990 archived pollutant rows.

**Government operational workflow:** Priority-area selection → seven pollutant cards and time trends → possible noncausal source indicators → station map and archive → 50-km-eligible PM2.5 XGBoost prediction → anomaly candidate investigation → investigation note CRUD.

**Source caveats:** Govt CSV snapshot source units/averaging periods are not verified; Open-Meteo/CAMS pollution and weather are modelled; model predictions are experimental; possible-source hints are rule-based screening indicators and not confirmed causes; priority-area list is hand-curated rather than population-density ranked; SHAP is model explainability rather than causal proof.

**Submission readiness:** Automated tests pass in this package, but on-machine MySQL connectivity, actual external API responses, map tiles, note CRUD and final live demonstration still need user confirmation. The local demonstration binds to `127.0.0.1`; it is not a secure multi-user government deployment.

## 40-mark rubric coverage

| Criteria | Evidence to demonstrate |
|---|---|
| Presentation (5) | Government problem definition, architecture, source distinctions, coherent 10-page workflow |
| Code Execution (20) | Running web+API, priority selection, modelled provider data, map, guarded XGBoost inference, historical analysis, error handling |
| Database (5) | MySQL schema, 570 stations / 3,990 records, relationships, read + CSV export + notes CRUD |
| Stakeholder Usage (5) | One clearly defined stakeholder: government official managing area monitoring and investigation workflow |
| Innovation (5) | Source-screening indicators, integration across data/ML/map/DB, anomaly review and explainability |

**Not implemented:** production authentication, scientifically validated source attribution, true population-density rankings, independently validated operational PM2.5 forecasts and real-time CPCB sensor streaming.
