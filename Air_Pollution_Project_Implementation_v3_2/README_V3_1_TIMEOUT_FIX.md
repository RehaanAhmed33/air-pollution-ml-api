# Version 3.1 — CPCB timeout fix and official CSV fallback

**This does not retrain models, change historical evaluation, or deploy to Render.** Your existing V3 remains a backup.

## Why the CPCB button timed out

The previous V3 code requested page after page from the entire India-wide dataset without first narrowing to a state. Any government-side delay or network timeout caused the lookup to fail. Version 3.1 requests the state-specific subset, with optional city filtering, and reports the category of timeout without exposing your API key.

This is not guaranteed to fix a network/server outage. A timeout does **not** establish that the API key is incorrect.

## Windows steps

1. Extract this ZIP to `C:\Users\TECH-GENIUSES\Air_Pollution_Project_Implementation_v3_1`.
2. In your Anaconda Prompt, stop Streamlit with Ctrl+C.
3. In the **same Anaconda Prompt** where you set your secret (or set it anew without sharing it):

```bat
cd /d "%USERPROFILE%\Air_Pollution_Project_Implementation_v3_1"
python check_cpcb_connection.py
```

4. If the diagnostic succeeds, or to try the new filtered lookup, run:

```bat
python -m streamlit run air_quality_v3_dashboard.py
```

5. Select **Stations & weather**, enter coordinates, leave the **State filter = Telangana** for Hyderabad, leave City blank initially, and click **Fetch CPCB-sourced monitoring station readings**. If needed, try **City filter = Hyderabad** (this excludes stations in other towns).

## If the government API still times out

Use the official **[CPCB data.gov.in dataset](https://www.data.gov.in/resource/real-time-air-quality-index-various-locations)**. Download its CSV using the **Download** button. Inside the same dashboard tab, upload it under **CPCB dataset CSV (optional)**. The dashboard will identify nearby station rows and show pollutant values with their stated units and timestamps.

The uploaded file is a **published snapshot**, not necessarily today's live observations. If the file does not contain latitude and longitude columns, the dashboard cannot match stations geographically and will show no results. If a pollutant unit is absent, its converted concentration is *unavailable*, not guessed. The OGD summary cannot by itself supply 168 consecutive measured hourly PM2.5 readings; live XGBoost forecasting remains blocked until verified history is available.

## Privacy and verification

Never send your API key, screenshots showing the key, or the full request URL containing `api-key=...`. You may share the sanitized output of `python check_cpcb_connection.py`.

To run tests:

```bat
python -m unittest discover -s tests -v
```

## API changes (optional)

Local FastAPI `/monitoring/cpcb` can now accept `state_filter=Telangana` and optionally `city_filter=Hyderabad`; **do not change your deployed Render service until the local version has been checked**.
