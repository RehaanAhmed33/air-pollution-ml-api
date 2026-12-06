> **V6 update:** If you already have the 570 stations and 3,990 readings in MySQL, skip Steps 1 and 4 below. See `README_V6_DASHBOARD.md` to run the upgraded dashboard with your existing database.

# Air Pollution Intelligence — MySQL Edition (V5)

This version uses **MySQL** instead of SQLite in the running Streamlit application. The trained XGBoost/FastAPI prediction flow is unchanged. It keeps the existing monitoring snapshots, station selection and research-note CRUD. **No new login or role management has been added.**

## Requirements

- Windows with Anaconda Prompt and Python installed
- **MySQL Server 8.0.16+** running on the computer (MySQL Workbench is a convenient graphical SQL editor, but the server is required)
- A MySQL account that has permission to create tables and read/write the `air_pollution_monitoring` database
- A network connection for the live weather/modelled pollution services

> MySQL Workbench alone is not the database server. Start/install **MySQL Server** as well.

## 1. Create the database

Open MySQL Workbench, connect to your local MySQL Server, open `setup_mysql.sql`, and execute it. It creates the empty database:

```sql
CREATE DATABASE IF NOT EXISTS air_pollution_monitoring
CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

You may use your existing local MySQL username/password, or create a dedicated account with permissions shown as examples in `setup_mysql.sql`. Keep the password private.

## 2. Extract ZIP and install packages

Extract `Air_Pollution_MySQL_v5.zip` to your Windows user directory, then in **Anaconda Prompt**:

```bat
cd /d "%USERPROFILE%\Air_Pollution_MySQL_v5"
python -m pip install -r requirements_dashboard.txt
```

## 3. Configure the MySQL connection

Enter these commands in the **same Anaconda Prompt window**. Replace YOUR_MYSQL_USERNAME and YOUR_MYSQL_PASSWORD with your own credentials (locally, never in chat/GitHub):

```bat
set "MYSQL_HOST=127.0.0.1"
set "MYSQL_PORT=3306"
set "MYSQL_DATABASE=air_pollution_monitoring"
set "MYSQL_USER=YOUR_MYSQL_USERNAME"
set "MYSQL_PASSWORD=YOUR_MYSQL_PASSWORD"
```

For example, `MYSQL_USER` might be `root` for an existing local development server. A dedicated limited-scope database account is preferable for future deployments. Database credentials are separate from any frontend login and **do not create role-based access**.

If you open a NEW Anaconda Prompt, re-enter these environment settings; `set` applies only to the current window. Never put real passwords in the distributed ZIP.

## 4. Migrate the saved pollution records into MySQL

The ZIP includes the original database **only as a read-only migration backup** at `migration/legacy_sqlite_backup.db`. The application does not connect to it.

For a **new, empty** MySQL database, run:

```bat
python migrate_sqlite_to_mysql.py
```

Expected row counts:

| Table | Initial records |
|---|---:|
| stations | 570 |
| readings | 3,990 |
| snapshots | 1 |
| research_notes | 0 (unless added/migrated later) |

This migration preserves database IDs and uses foreign keys. It **refuses to run into a non-empty database**, protecting existing records. Do not erase an existing MySQL database just to re-run the migration. If you have added notes to your old SQLite file, replace the bundled migration backup with that latest original file before migrating (keep its own separate backup first).

Verify the result:

```bat
python check_mysql.py
```

A correct initial result is `MySQL connection: OK`, then the table counts above. If the server is down, the script reports an error without printing the password.

## 5. Start the application

```bat
python -m streamlit run simple_location_dashboard.py
```

Visit `http://localhost:8501` in your browser. The main location → XGBoost forecast → pollutants → alert → trend graph remains the same.

Streamlit's sidebar includes:

- **MySQL Multi Pollutant Database** — inspect saved CPCB snapshots, filter cities/stations, import new CSVs.
- **Station Notes CRUD** — create, read, update and delete original research notes without editing government readings.
- **Anomaly Review** — scientific analysis of historical pollution anomalies.

You can also start the historical dashboard separately:

```bat
python -m streamlit run air_quality_v3_dashboard.py
```

The optional archived-government-data section of the simple dashboard now retrieves data from MySQL, not SQLite.

## 6. Demonstrate CRUD (for the marking rubric)

1. Open **Station Notes CRUD** in the sidebar.
2. Choose a station and **Create** a note.
3. **Read** it in the table.
4. **Update** its text.
5. **Delete** with confirmation.
6. Restart the app and demonstrate that other saved data persists.

The `research_notes.station_id` foreign key points to `stations.id`; imported monitoring records remain read-only. Editing pages have **no new authentication** (by request), so use the CRUD feature for a trusted local demonstration only, not as a public write endpoint.

## 7. Optional data-source refresh

If you acquire a new official CSV, import it from the MySQL database page. The same exact file hash is ignored on a second upload. Multiple snapshots with different source times may accumulate, but they do **not** automatically become verified hourly pollutant data or validate live XGBoost accuracy.

## Test commands

```bat
python -m unittest discover -s tests -v
python -m unittest discover -s tests_simple -v
python -m unittest discover -s tests_live -v
python -m unittest discover -s tests_alert -v
python -m unittest discover -s tests_xgboost -v
python -m unittest discover -s tests_mysql -v
```

These are offline tests using stubs/mocks where appropriate. They **do not replace a real MySQL Server integration test**; run `check_mysql.py`, migration and a CRUD demonstration on your own machine to verify that part.

## Common problems

- `MySQL driver missing`: run `python -m pip install mysql-connector-python`
- `Can't connect to MySQL server`: check that **MySQL Server** is running, host and port are correct.
- `Access denied`: check local MySQL username/password and privileges; never send your password to chat.
- `Unknown database`: execute `setup_mysql.sql` first.
- `MySQL already contains records`: the safe migration script only works with an empty database. Use the existing data or make a separate clean target database deliberately.
- `No historical XGBoost results`: the pretrained model/test output files were never bundled with the prior cleaned ZIP. The deployed XGBoost API can still handle eligible predictions. For offline model execution put `xgboost_advanced.joblib` in the project root; for historical validation provide your saved test prediction CSV separately.

**Data note:** Historical XGBoost test accuracy is separate from the experimental live predictions made using Open-Meteo/modelled and imputed inputs. The government CSV's values have unverified units/averaging periods.
