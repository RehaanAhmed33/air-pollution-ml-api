# Government Air Pollution Intelligence — V5.2
## Responding to final demo feedback (6 December 2026)

**Base:** V5.1 (not V4). V5.1's nationwide station selection, one top-bar location search, and coordinate-validation rules are preserved.

### 1. Why a dot appeared instead of an increasing/decreasing trend
The project's MySQL database stores one archived CPCB/OGD CSV snapshot (1 snapshot, 570 stations, 3,990 pollutant records). Most station/pollutant pairs have just one source timestamp, commonly 26 November 2026. A single point **cannot demonstrate a temporal increase or decrease**. Connecting or repeating it would be scientifically misleading.

### 2. What the Archived Station Records page now does
- One **dropdown** for ONE pollutant at a time (not seven simultaneous checkboxes).
- A separate **Government archived snapshot value** panel showing the exact raw imported number and timestamp, with source units/averaging periods explicitly unverified.
- A separate **Recent hourly trend (modelled, not measured)** line graph using Open-Meteo/CAMS hourly data at the archived station's saved latitude/longitude. The backend already requests all seven pollutants; the V5.2 API now exposes *past-only* modelled observations with their IST timestamps.
- Up to **72 real provider hours** are plotted; null/missing values remain gaps. The last provider future-hour forecast is NOT plotted as past history.
- A net change over the visible modelled interval helps show increases/decreases. This is **not a change measured by the actual CPCB station**.
- One-pollutant CSV export includes the **archived** records only; modelled data is never mixed into the official CSV.
- If the external provider is offline, the app honestly shows that the hourly graph is unavailable. It still displays the archived source snapshot from MySQL.

### 3. One Government Overview instead of two overlapping pages
Removed the redundant **Air Quality & Sources** sidebar page. Merged its **possible pollution-source indicators** into Government Overview; Government Overview already contained seven pollutant cards, modelled PM2.5 hourly changes, weather, priority areas, archive coverage and anomaly research evidence.

The single top search bar remains, as do the map's *city/station filters* (not a duplicate free-text geocoder). Manual coordinates remain on the **PM2.5 Forecast** page, where the station selector and map pin also work.

### 4. Safeguards retained
- Only one stakeholder: Government.
- Archived CPCB/OGD values ≠ modelled Open-Meteo/CAMS hourly series ≠ our experimental XGBoost prediction.
- Government source values have unverified units/averaging periods.
- Outside supported broad Indian geographic operating box (including 0,0), air-quality/forecast calls are rejected.
- XGBoost is allowed only within the existing 50 km historical training-site screen; results are not independently verified operational forecasts.
- Possible-source indicators and flagged anomalies are NOT confirmed causes/incidents.

### Testing
**145 automated tests passed**, with two deserialization version warnings for old model artifacts; Python and JavaScript syntax checks passed. Modelled hourly-series parser tests include seven pollutant keys, provider future-hour exclusion and missing-value gaps.

Still to verify on your Windows laptop: real external provider responses, map tiles, station-specific hourly graphs, MySQL CRUD, and live XGBoost.
