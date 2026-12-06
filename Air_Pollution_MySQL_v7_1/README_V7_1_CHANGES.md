# V7.1 Changes, Testing and Limitations

## Fixed

1. **Citizen categories:** Last **24 distinct consecutive modelled PM2.5 hours**, all with valid units and ending at the provider's current hour. If any hour is missing, category is **Unavailable**. Calculated mean is compared with CPCB PM2.5 24-hour concentration breakpoints: Good <=30, Satisfactory <=60, Moderate <=90, Poor <=120, Very Poor <=250, Severe >250 µg/m³. The user sees source and time, and this is *not official multi-pollutant AQI*. No projected next-hour value affects this category.
2. **Next-hour XGBoost:** Displayed separately as an experimental PM2.5 forecast. Allowed only for locations within the pre-existing **50 km historical training coverage cutoff**. An out-of-coverage location still gets 24-hour modelled PM2.5 assessment if complete history is available.
3. **Government:** No CPCB category assigned to **instantaneous** pollutant values. All raw values remain modelled provider output; the source hints are **project-screening heuristics**, not CPCB cutoff categories or confirmed causes. Sunlight-driven ozone indication requires both an elevated ozone pattern and weather-provided shortwave radiation.
4. **Researcher:** No hourly CPCB category. Researcher screen clearly identifies view selection / optional shared access-code gate, **not production user authentication**.

## What has not changed

- Trained XGBoost algorithm and its 32 saved features.
- Weather / air quality provider, FastAPI model service, MySQL schema, imported data, CRUD, saved historical results.
- All seven pollutant charts and map selection.

## Running locally

1. Download/extract ZIP. Open a Command Prompt **inside the folder containing `web_server.py`**.
2. Install requirements: `python -m pip install -r requirements_web.txt`.
3. If using archived MySQL government stations, start MySQL server and configure in **the same** Command Prompt: `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`. Use your own password; do not paste it in chat.
4. Run `python web_server.py` and open `http://127.0.0.1:8000`.
5. Optional researcher shared demo code: `set "RESEARCHER_ACCESS_CODE=YOUR_PRIVATE_CODE"` before launching; when unset, researcher view is open to anyone visiting the site. This is **not full authorization**.
6. If port 8000 is busy: `set "PORT=8001"` then run again and open `http://127.0.0.1:8001`.
7. To stop: Ctrl+C in the terminal. Do **not** rerun SQLite-to-MySQL migration on a populated MySQL database.

## Demonstration checklist

- Government: select Delhi / Hyderabad (priority areas); check all seven numbers and possible source hints. Search a stored MySQL station, if database configured. Confirm no erroneous hourly CPCB category is shown.
- Citizen: click a point on Leaflet map, see PM2.5 24h mean and corresponding category. Click an area >50 km from trained sites and confirm next-hour XGBoost forecast unavailable, but 24-hour assessment still shown. Test no internet / missing history: no misleading classification.
- Researcher: select PM2.5 and compare the XGBoost forecast to persistence and provider, then choose NO₂ to see external model only. Check historical saved evaluation.

## Test evidence and restrictions

Python/API tests use synthetic provider fixtures, not real CPCB sensors or independent field measurements. Browser JS modules passed syntax checking. A live run on your Windows laptop with the deployed model, Open-Meteo and MySQL remains necessary. Do not claim the model's historical R² proves accuracy for new modelled inputs.

CPCB reference: https://airquality.cpcb.gov.in/ccr_docs/About_AQI.pdf
