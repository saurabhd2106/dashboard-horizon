"""Provision the Horizon Superset workspace via the REST API.

Order:
  1. Create/update the `Horizon Analytics` database connection.
  2. Register every view as a dataset.
  3. Create all charts and assemble the six dashboards (layout + native filters).
  4. Run the security module (roles, RLS, dashboard grants, demo users).

Idempotent: safe to re-run; existing objects are updated in place.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import settings  # noqa: E402
from superset_api import SupersetClient  # noqa: E402
from definitions import dashboards as dashboards_def  # noqa: E402
from definitions import layout  # noqa: E402
from definitions import theme  # noqa: E402
from definitions.datasets import DATASETS  # noqa: E402


def main() -> None:
    client = SupersetClient(
        settings.SUPERSET_BASE_URL,
        settings.SUPERSET_ADMIN_USERNAME,
        settings.SUPERSET_ADMIN_PASSWORD,
    )
    client.wait_until_ready()
    client.login()

    # 1. Database connection
    db_id = client.upsert_database(
        settings.HORIZON_DB_DISPLAY_NAME, settings.HORIZON_SQLALCHEMY_URI
    )

    # 2. Datasets
    ds_ids = {}
    for name in DATASETS:
        ds_ids[name] = client.upsert_dataset(db_id, name)

    # 3. Charts + dashboards
    for dash in dashboards_def.build(ds_ids):
        print(f"[provision] building dashboard: {dash['title']}")
        for row in dash["rows"]:
            for cell in row:
                cell["name"] = cell["payload"]["slice_name"]
                cell["chart_id"] = client.upsert_chart(cell["payload"])

        banner_cfg = theme.BANNERS.get(dash["title"], {})
        banner_html = theme.banner(
            dash["title"],
            banner_cfg.get("subtitle", dash.get("description", "")),
            accent=banner_cfg.get("accent", "#2563eb"),
        )
        position = layout.build_position(dash["title"], dash["rows"], banner_html=banner_html)
        chart_ids = [cell["chart_id"] for row in dash["rows"] for cell in row]

        for f in dash.get("filters", []):
            f["dataset_id"] = ds_ids[f["dataset"]]
        native_filters = layout.build_native_filters(dash.get("filters", []), chart_ids)

        client.upsert_dashboard({
            "dashboard_title": dash["title"],
            "slug": dash["slug"],
            "position_json": json.dumps(position),
            "json_metadata": json.dumps(layout.json_metadata(native_filters)),
            "css": theme.DASHBOARD_CSS,
            "published": True,
        })

    # 4. Security (roles, RLS, dashboard grants, demo users) - app context
    print("[provision] applying security (roles, RLS, users)...")
    subprocess.run(
        [sys.executable, "-m", "definitions.security"],
        cwd=settings.SCRIPTS_DIR,
        check=True,
    )
    print("[provision] complete")


if __name__ == "__main__":
    main()
