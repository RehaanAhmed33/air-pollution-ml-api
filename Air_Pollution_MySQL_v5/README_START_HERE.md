# START HERE — Air Pollution MySQL V5

The database backend is **MySQL**, replacing SQLite for the running application. The model, alerts, graphs, research dashboards and API are preserved. No new application login/roles were added.

**Read [`README_MYSQL.md`](README_MYSQL.md)** and follow the numbered steps:
1. Install/start MySQL Server and create `air_pollution_monitoring` database using `setup_mysql.sql`.
2. Run `python -m pip install -r requirements_dashboard.txt`.
3. Configure MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD and MYSQL_DATABASE **privately** in Anaconda Prompt.
4. Run `python migrate_sqlite_to_mysql.py` once against your empty MySQL database.
5. Run `python check_mysql.py` and expect **570 stations, 3,990 readings, 1 snapshot**.
6. Start `python -m streamlit run simple_location_dashboard.py`.
7. Demonstrate the MySQL Database page and Station Notes CRUD page.

The old `.db` file remains under `migration/` as a one-time source backup; the running dashboard **does not use SQLite**.
