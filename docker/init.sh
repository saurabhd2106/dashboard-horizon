#!/usr/bin/env bash
#
# One-shot initialization for Apache Superset.
# Runs DB migrations, creates the admin user, and loads default roles/permissions.
# Safe to run repeatedly: every step here is idempotent.
set -euo pipefail

echo "[init] Upgrading Superset metadata database..."
superset db upgrade

echo "[init] Creating admin user (${SUPERSET_ADMIN_USERNAME})..."
superset fab create-admin \
  --username "${SUPERSET_ADMIN_USERNAME}" \
  --firstname "${SUPERSET_ADMIN_FIRST}" \
  --lastname "${SUPERSET_ADMIN_LAST}" \
  --email "${SUPERSET_ADMIN_EMAIL}" \
  --password "${SUPERSET_ADMIN_PASSWORD}" \
  || echo "[init] Admin user already exists, skipping."

echo "[init] Initializing roles and permissions..."
superset init

echo "[init] Superset initialization complete."
