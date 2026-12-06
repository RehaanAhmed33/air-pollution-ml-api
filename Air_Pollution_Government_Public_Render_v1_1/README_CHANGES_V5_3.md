# Air Pollution Intelligence — Government Final V5.3

## Change requested after testing V5.2 (6 December 2026)

The **Archived Station Records** page no longer contains the **Archive from** and **Archive to** date inputs. The MySQL CPCB/OGD snapshot is sparse, so manually choosing dates often returned nothing. Keeping irrelevant date filters made the interface confusing for government reviewers.

### What to do now
1. Select **Archived Station Records**.
2. Choose a station and **one pollutant**.
3. The application retrieves **all available archived records** for that station/pollutant.
4. A separate **modelled hourly time-series** from Open-Meteo/CAMS is shown where provided; it must not be described as measured history at the archived station.
5. Use **Update** to refresh data or **Export selected pollutant** to download the stored source rows.

No changes were made to the station directory, local XGBoost inference, government-only overview, 50 km historical-site rule, India geographic-window validation, MySQL schema, or source data. The underlying API may still accept optional date parameters, but the default UI no longer exposes them.

Run in Anaconda Prompt from the extracted `Air_Pollution_Government_Final_v5_3` folder:
```
set "MYSQL_HOST=127.0.0.1"
set "MYSQL_PORT=3306"
set "MYSQL_DATABASE=air_pollution_monitoring"
set "MYSQL_USER=root"
set "MYSQL_PASSWORD=YOUR_PRIVATE_PASSWORD"
python check_mysql.py
python web_server.py
```

Use your private MySQL password locally, and don't rerun migration if the MySQL archive is already populated.
