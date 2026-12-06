-- Run once in MySQL Workbench as an administrator.
-- Creates the project database; tables are created by mysql_store.py.
CREATE DATABASE IF NOT EXISTS air_pollution_monitoring
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
-- In MySQL Workbench, optionally create a separate application database user:
-- CREATE USER 'airpoll_app'@'localhost' IDENTIFIED BY 'A_NEW_PRIVATE_STRONG_PASSWORD';
-- GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, INDEX, REFERENCES
--    ON air_pollution_monitoring.* TO 'airpoll_app'@'localhost';
-- Do not paste the real password into ChatGPT or commit it to GitHub.
