"""Load the Horizon demo CSVs into the `horizon` Postgres database.

Steps:
  1. Ensure the `horizon` database exists (created defensively here as well as
     by the Postgres initdb script).
  2. Load every CSV in dataset/ into a typed table (idempotent: replace).
  3. Run sql/views.sql to (re)create the analytical views the dashboards use.

Safe to re-run at any time.
"""

from __future__ import annotations

import os
import sys

import pandas as pd
from sqlalchemy import create_engine, text

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import settings  # noqa: E402

# filename -> (table_name, [date columns to parse])
TABLES = {
    "bank_balances.csv": ("bank_balances", ["balance_date"]),
    "customers.csv": ("customers", []),
    "data_quality_flags.csv": ("data_quality_flags", ["detected_at"]),
    "debtor_balances.csv": ("debtor_balances", ["balance_date"]),
    "godowns.csv": ("godowns", []),
    "inventory_levels.csv": ("inventory_levels", ["snapshot_date", "receipt_date"]),
    "purchase_orders.csv": ("purchase_orders", ["po_date", "expected_delivery"]),
    "routes.csv": ("routes", []),
    "sales_targets.csv": ("sales_targets", ["target_month"]),
    "sales_vouchers.csv": ("sales_vouchers", ["voucher_date"]),
    "skus.csv": ("skus", []),
    "stock_movements.csv": ("stock_movements", ["movement_date"]),
    "superset_users.csv": ("superset_users", []),
    "suppliers.csv": ("suppliers", []),
    "sync_log.csv": ("sync_log", ["synced_at"]),
}


def ensure_database() -> None:
    """Create the analytics database if it is not already present."""
    engine = create_engine(
        settings.sqlalchemy_url(settings.MAINTENANCE_DB),
        isolation_level="AUTOCOMMIT",
        future=True,
    )
    with engine.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": settings.HORIZON_DB},
        ).scalar()
        if not exists:
            print(f"[load] creating database '{settings.HORIZON_DB}'")
            conn.execute(text(f'CREATE DATABASE "{settings.HORIZON_DB}"'))
        else:
            print(f"[load] database '{settings.HORIZON_DB}' already exists")
    engine.dispose()


def reset_schema(engine) -> None:
    """Drop and recreate the public schema for a clean, idempotent load.

    The horizon DB is dedicated to this demo data, so resetting public is the
    simplest way to avoid view/table dependency errors on re-runs.
    """
    raw = engine.raw_connection()
    try:
        cur = raw.cursor()
        cur.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")
        raw.commit()
        cur.close()
    finally:
        raw.close()
    print("[load] public schema reset")


def load_tables(engine) -> None:
    for filename, (table, date_cols) in TABLES.items():
        path = os.path.join(settings.DATASET_DIR, filename)
        if not os.path.exists(path):
            print(f"[load] WARNING: {path} not found, skipping")
            continue
        df = pd.read_csv(path)
        for col in date_cols:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")
        df.to_sql(
            table,
            engine,
            if_exists="replace",
            index=False,
            chunksize=2000,
            method="multi",
        )
        print(f"[load] {table}: {len(df):,} rows")


def run_views(engine) -> None:
    views_path = os.path.join(settings.SQL_DIR, "views.sql")
    if not os.path.exists(views_path):
        print(f"[load] WARNING: {views_path} not found, skipping views")
        return
    with open(views_path, "r", encoding="utf-8") as fh:
        sql = fh.read()
    # Use the raw DBAPI connection so the multi-statement script runs as-is and
    # Postgres "::" casts are not misread as SQLAlchemy bind parameters.
    raw = engine.raw_connection()
    try:
        cur = raw.cursor()
        cur.execute(sql)
        raw.commit()
        cur.close()
    finally:
        raw.close()
    print("[load] analytical views created")


def main() -> None:
    print(f"[load] target: {settings.HORIZON_SQLALCHEMY_URI}")
    ensure_database()
    engine = create_engine(settings.HORIZON_SQLALCHEMY_URI, future=True)
    try:
        reset_schema(engine)
        load_tables(engine)
        run_views(engine)
    finally:
        engine.dispose()
    print("[load] done")


if __name__ == "__main__":
    main()
