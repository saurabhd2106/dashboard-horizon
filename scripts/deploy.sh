#!/usr/bin/env bash
#
# One-command deploy for the Horizon Global Superset demo.
# Brings up the stack, then loads the demo data and builds every dataset,
# chart, dashboard, role, RLS rule and demo user. Re-runnable.
#
# Usage:  ./scripts/deploy.sh
set -euo pipefail

# Run from the repository root regardless of where the script is invoked.
cd "$(dirname "$0")/.."

COMPOSE="docker compose"
PORT="${SUPERSET_PORT:-8088}"

echo "==> Building images and starting the core stack..."
$COMPOSE up -d --build

echo "==> Waiting for Superset to become healthy..."
for i in $(seq 1 90); do
  if curl -fsS "http://localhost:${PORT}/health" >/dev/null 2>&1; then
    echo "    Superset is healthy."
    break
  fi
  if [ "$i" -eq 90 ]; then
    echo "    Superset did not become healthy in time; check: $COMPOSE logs superset" >&2
    exit 1
  fi
  sleep 5
done

echo "==> Loading demo data and provisioning dashboards (this runs the loader,"
echo "    REST provisioning, and security setup inside a one-shot container)..."
$COMPOSE run --rm horizon-provision

cat <<EOF

============================================================
  Horizon Global demo is ready.

  URL:    http://localhost:${PORT}
  Admin:  ${SUPERSET_ADMIN_USERNAME:-admin} / ${SUPERSET_ADMIN_PASSWORD:-admin}

  Demo users (password: ${DEMO_USER_PASSWORD:-horizon}):
    exec_viewer     - Executive: all 6 dashboards + all charts
    branch_manager  - Sales/Inventory/Debtors, only those charts, Blantyre only (RLS)
    sales_analyst   - Sales Analytics only + only its charts

  Dashboards: Executive, Sales Analytics, Inventory, Debtors,
              Finance, Data Quality & Sync Monitor
============================================================
EOF
