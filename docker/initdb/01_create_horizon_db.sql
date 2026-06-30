-- Creates the dedicated analytics database for the Horizon demo data.
-- This runs automatically the first time the Postgres data volume is initialized.
-- (load_data.py also creates the database defensively, so re-runs on an existing
--  volume still work.)
SELECT 'CREATE DATABASE horizon'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'horizon')\gexec
