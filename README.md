# Horizon Global - Apache Superset Demo

A self-contained, **deploy-anywhere** [Apache Superset](https://superset.apache.org/)
demo for Horizon Global Limited (FMCG distribution, Malawi). One command brings up
Superset + Postgres + Redis, loads the demo dataset, and builds **six dashboards**,
**50 charts**, role-based access and row-level security from scripts.

Everything is reproducible: run [`scripts/deploy.sh`](scripts/deploy.sh) on any host
with Docker and you get an identical, fully-populated instance.

## What gets built

Six dashboards (matching the demo specification):

| Dashboard | Highlights |
| --- | --- |
| **Executive Dashboard** | Revenue this month vs target (MWK 505.9m / 116%), gross margin, cash position, receivables, branch split (Blantyre 65% / Lilongwe 35%) |
| **Sales Analytics** | Sales by branch/route/product/customer/salesperson, route achievement gauges, monthly trend with forecast, OTIF panel, live filters |
| **Inventory** | Total stock value (~MWK 104m), reorder alerts (Wild Cat flagged red), stock by location, aging, stock movements |
| **Debtors** | Receivables aging buckets, top overdue customers, credit exposure vs limit, receivables trend + collection forecast |
| **Finance** | Cash position, bank-balance trends, revenue vs COGS, gross-margin trend, profit by category |
| **Data Quality & Sync Monitor** | Tally sync health (runs, records, anomalies, success rate), sync activity, sync log and data-quality flags |

Three demo users with **role-based access** are created automatically. Each role
differs on two axes: which **dashboards** it can open (via `DASHBOARD_RBAC`) and which
**charts/datasets** it can see (via per-dataset access). The Branch Manager is further
restricted by **row-level security** to a single branch's data.

## Architecture

```text
dataset/*.csv ──> load_data.py ──> Postgres "horizon" DB (tables + analytical views)
                                          │
docker compose up ──> Superset (healthy) ─┤
                                          ▼
                              provision_superset.py (REST API)
                                  ├─ database connection
                                  ├─ 29 datasets
                                  ├─ 50 charts
                                  ├─ 6 dashboards (+ native filters)
                                  └─ 3 roles (dashboard + chart RBAC) + RLS + 3 demo users
```

## Stack services

| Service | Purpose | Port |
| --- | --- | --- |
| `superset` | Superset web server (Gunicorn) | 8088 |
| `superset-init` | One-shot: DB migrations + admin user, then exits | — |
| `superset-worker` / `superset-worker-beat` | Celery worker + scheduler | — |
| `postgres` | Superset metadata DB **and** the `horizon` analytics DB | — |
| `redis` | Cache + Celery broker / results backend | — |
| `horizon-provision` | One-shot (profile): loads data + builds everything | — |

Postgres drivers and Python deps (`psycopg2-binary`, `redis`, `python-dotenv`) are baked
into the local [`Dockerfile`](Dockerfile), which extends `apache/superset:4.1.1`.

## Prerequisites

- Docker Engine 20.10+ with the Docker Compose v2 plugin (`docker compose`)
- Outbound access to pull `apache/superset`, `postgres:16` and `redis:7` images
- The demo CSVs in [`dataset/`](dataset/)

## Deploy (one command)

```bash
./scripts/deploy.sh
```

This builds the images, starts the stack, waits for Superset to be healthy, then runs the
loader + provisioner inside a one-shot container. When it finishes, open
**http://localhost:8088**.

### Manual equivalent

```bash
docker compose up -d --build           # start the stack (provisioner is profiled out)
docker compose run --rm horizon-provision   # load data + build dashboards + security
```

### Re-running

Everything is idempotent. To rebuild dashboards/data after a change:

```bash
docker compose run --rm horizon-provision
```

## Logins

Admin (from [`.env`](.env)): **`admin` / `admin`**

Demo users (password `horizon`, configurable via `DEMO_USER_PASSWORD`):

| Username | Role | Dashboards | Charts visible | Data scope |
| --- | --- | --- | --- | --- |
| `exec_viewer` | `Horizon_Executive` | All six | **All charts** (`all_datasource_access`) | All branches |
| `branch_manager` | `Horizon_BranchManager` | Sales, Inventory, Debtors | Only charts on those dashboards' datasets | **Blantyre only** (RLS) |
| `sales_analyst` | `Horizon_SalesAnalyst` | Sales Analytics only | Only charts on the Sales Analytics datasets | All branches |

**Dashboard access** is enforced by the `DASHBOARD_RBAC` feature flag (per-dashboard role
grants). **Chart visibility** is enforced by per-dataset `datasource access` permissions:
non-executive roles are granted access to *exactly* the datasets behind the dashboards they
can open, so their Charts list and queries are limited to those charts. **Row-level
security** filters every dataset with a `branch` column, so the Branch Manager only ever
sees their own branch's rows.

> [!NOTE]
> Superset has no per-chart RBAC *within* a dashboard - a chart's visibility follows its
> dataset. Where dashboards share a dataset (e.g. `v_top_products` feeds both Executive and
> Sales Analytics charts), a scoped role can see all charts built on the datasets it was
> granted, even ones placed on dashboards it cannot open. This is expected Superset behaviour.

## Configuration

All tunable values live in [`.env`](.env):

- **Postgres**: `POSTGRES_*`, `DATABASE_*`
- **Analytics DB**: `HORIZON_DB` (default `horizon`)
- **Redis**: `REDIS_HOST`, `REDIS_PORT`
- **Admin user**: `SUPERSET_ADMIN_*`
- **Demo users**: `DEMO_USER_PASSWORD`
- **Provisioning target**: `SUPERSET_BASE_URL`
- **Security**: `SUPERSET_SECRET_KEY`

> [!IMPORTANT]
> A default `SUPERSET_SECRET_KEY` ships so the stack runs out of the box.
> Generate your own before any shared use: `openssl rand -base64 42`.

## Project layout

```text
docker-compose.yml          Stack definition (+ horizon-provision one-shot)
Dockerfile                  Superset image + drivers
superset_config.py          Superset runtime config (DB, cache, Celery)
docker/initdb/              Creates the horizon database on first boot
dataset/                    The demo CSVs (source data)
scripts/
  deploy.sh                 One-command end-to-end deploy
  load_data.py              CSV -> Postgres horizon DB + views
  sql/views.sql             All analytical views (business logic)
  superset_api.py           Idempotent Superset REST client
  provision_superset.py     Orchestrates connection/datasets/charts/dashboards
  definitions/
    datasets.py             Datasets to register
    charts.py               Per-viz chart builders
    dashboards.py           The six dashboard layouts
    layout.py               position_json + native filters
    security.py             3 roles, per-dataset chart visibility, RLS, grants, users
```

## Data model

The demo data loads into a dedicated **`horizon`** database (separate from Superset's
metadata DB). Raw tables mirror each CSV; SQL views in
[`scripts/sql/views.sql`](scripts/sql/views.sql) hold the business logic (margins, aging,
achievement, current stock, KPIs) so charts stay simple and figures match the spec exactly.

## Note on OTIF (service metrics)

The source CSVs contain **no delivery on-time / in-full data**, so OTIF cannot be computed
from source. The `v_otif_overall` and `v_otif_by_route` views reproduce the specification's
headline service figures (overall OTIF 78%, on-time 85%, in-full 91%, route BLT-3 weakest)
as **clearly-labelled illustrative values** for the demonstration. Once real delivery data
is available, replace those two views and the OTIF charts update automatically.

## Common operations

```bash
docker compose ps                       # service status
docker compose logs -f superset         # web server logs
docker compose down                     # stop (keeps data)
docker compose down -v                  # stop and DELETE all data/volumes
docker compose run --rm horizon-provision   # rebuild data + dashboards
```

## Troubleshooting

- **Provisioner can't reach Superset**: it waits on `http://superset:8088/health`; check
  `docker compose logs superset` and that `superset-init` exited 0 (`docker compose ps -a`).
- **Charts show "No results"**: confirm the loader ran (`docker compose run --rm horizon-provision`)
  and that the `horizon` database has data (`docker compose exec postgres psql -U superset -d horizon -c '\dv'`).
- **Image pulls stall**: ensure outbound access to Docker Hub for `apache/superset`, `postgres:16`, `redis:7`.
- **CSRF / broken assets**: usually a changed `SUPERSET_SECRET_KEY` - keep it stable.
