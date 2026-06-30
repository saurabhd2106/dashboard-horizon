"""Shared configuration for the Horizon provisioning scripts.

All values come from environment variables (see .env), so the same scripts run
unchanged inside Docker Compose or directly on a host.
"""

from __future__ import annotations

import os

try:  # optional: load a local .env when running outside Docker
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


def env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


# --- Postgres ----------------------------------------------------------------
DB_HOST = env("DATABASE_HOST", "postgres")
DB_PORT = env("DATABASE_PORT", "5432")
DB_USER = env("DATABASE_USER", env("POSTGRES_USER", "superset"))
DB_PASSWORD = env("DATABASE_PASSWORD", env("POSTGRES_PASSWORD", "superset"))
# Maintenance DB used only to create the analytics DB if it does not exist.
MAINTENANCE_DB = env("DATABASE_DB", env("POSTGRES_DB", "superset"))
HORIZON_DB = env("HORIZON_DB", "horizon")


def sqlalchemy_url(database: str) -> str:
    return (
        f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}"
        f"@{DB_HOST}:{DB_PORT}/{database}"
    )


# The SQLAlchemy URI Superset uses to reach the analytics DB (same network).
HORIZON_SQLALCHEMY_URI = sqlalchemy_url(HORIZON_DB)


# --- Superset API ------------------------------------------------------------
SUPERSET_BASE_URL = env("SUPERSET_BASE_URL", "http://superset:8088").rstrip("/")
SUPERSET_ADMIN_USERNAME = env("SUPERSET_ADMIN_USERNAME", "admin")
SUPERSET_ADMIN_PASSWORD = env("SUPERSET_ADMIN_PASSWORD", "admin")

# Password assigned to every provisioned demo user.
DEMO_USER_PASSWORD = env("DEMO_USER_PASSWORD", "horizon")


# --- Paths -------------------------------------------------------------------
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_DIR = env("DATASET_DIR", os.path.join(os.path.dirname(SCRIPTS_DIR), "dataset"))
# Inside the provision container the dataset is mounted next to scripts.
if not os.path.isdir(DATASET_DIR):
    _alt = os.path.join(os.path.dirname(SCRIPTS_DIR), "dataset")
    DATASET_DIR = _alt if os.path.isdir(_alt) else os.path.join(SCRIPTS_DIR, "..", "dataset")

SQL_DIR = os.path.join(SCRIPTS_DIR, "sql")

# Logical name of the database connection created inside Superset.
HORIZON_DB_DISPLAY_NAME = "Horizon Analytics"
