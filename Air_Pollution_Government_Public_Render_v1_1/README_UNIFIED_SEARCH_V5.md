# Unified Government Search — Final V5.1

The top-header search is the **single shared city and archived-monitoring-station search** across all Government views. Typing `hyd` lists the project-curated Hyderabad reference point and named stations stored in the MySQL government archive. Select a suggestion to change the location consistently. A city reference point is NOT a city-wide air-pollution average.

- **Air Quality & Sources**: no duplicate lower city search. Latitude/longitude manual entry remains optional.
- **Monitoring Station Map**: city/station filters locate archived station markers in the saved directory; select a station to inspect its archive or open its PM2.5 forecast.
- **PM2.5 AI Forecast**: archived station selectors, map pin and coordinates all select an exact geographic point. A forecast uses modelled air-quality/weather input for the provider grid, not actual live readings from that station. The historical 50 km site-coverage restriction still applies.
- **India location safeguard (V5.1)**: coordinates outside the project's broad geographic operating window (6–37.5° N, 68–97.5° E), e.g. (0,0), are refused by the Air Quality and Forecast pages and by all three `/api/live`, `/api/weather`, and `/api/predict` endpoints. This bounding rectangle is an approximate operating window, not a precise national border; the independent 50 km ML restriction still applies within it.

Do not use the project's archived government station values as verified hourly sensor measurements; original CSV units and averaging periods were not independently verified.
