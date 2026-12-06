# Start Here — Public Render V1.1

This project is the **database-free, public read-only** version of Government Final V5.3. It uses `migration/legacy_sqlite_backup.db` and never connects to the user's local MySQL.

Read **README_PUBLIC_RENDER.md** for GitHub and Render deployment steps.

`/api/health`: verify `archive.connected=true`, `mode=public-read-only`, `stations=570`, `readings=3990`.

`/api/live?lat=17.385&lon=78.4867`: separate Open-Meteo/CAMS environmental data service; it can fail if offline, and must not be substituted with archived snapshot values.

Local Government Final V5.3, with private MySQL CRUD, is maintained on the `government-final-v5.3` Git branch.
