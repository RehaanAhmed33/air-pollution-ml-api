> **MySQL V5 note:** These are earlier feature instructions. The active database and startup instructions are in [`README_MYSQL.md`](README_MYSQL.md).

# V3.2 — CPCB CSV fallback for a slow government API

Your diagnostic `Read timed out` means the HTTP connection started, but the government server did not return a response in the allotted time. It does **not** establish an invalid key. Do not increase request timeouts indefinitely. This update leaves existing ML models and historical dashboard results unchanged.

## Windows setup

Extract the V3.2 ZIP into your user folder, then run in Anaconda Prompt:

```bat
cd /d "%USERPROFILE%\Air_Pollution_Project_Implementation_v3_2"
python -m unittest discover -s tests -v
python -m streamlit run air_quality_v3_dashboard.py
```

Go to **Stations & weather**. On the [official OGD India CPCB dataset page](https://data.gov.in/resource/real-time-air-quality-index-various-locations), try **Download → CSV**. Upload it using **CPCB dataset CSV (optional)**. State = `Telangana`. If CSV rows have no geographic coordinates, set **City filter = Hyderabad** to display station names and measurements **without claiming those stations are nearby**. If the portal will not provide a CSV, do not invent a substitute; keep the historical dashboard and modelled-air display working.

The official resource normally identifies station, city, state, latitude, longitude, pollutant, and summary readings. A particular export can differ. If coordinates are available, the dashboard calculates a station distance using those coordinates. If not, location is unverified and no distance/map is displayed.

**Data safety:** CSV imports are snapshots, not current live monitoring; units and averaging periods are checked, not guessed. Missing unit means converted concentration is unavailable. The CSV does NOT provide the model's required 168 consecutive hourly PM2.5 observations. Forecasts remain refused without verified history. Do not share your data.gov.in API key.

**Old working files are unaffected** unless you explicitly replace the previous folder. Nothing is deployed to Render. The new tests cover both geo-coordinates and name-only station rows.
